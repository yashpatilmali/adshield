"""Runs the rule catalogue over an ad and returns clean, non-overlapping evidence."""
import re
from dataclasses import dataclass

from app.engines.link_analyzer import analyze_links
from app.engines.price_analyzer import analyze_prices
from app.engines.rules import RULES, SIGNAL_PATTERNS
from app.engines.text_utils import is_negated, normalize, overlaps, trim_span
from app.models.rule import DIMENSION_LABELS, SEVERITY_RANK, Rule
from app.schemas.audit import Finding, LinkCheck, Signal

REPEAT_FACTOR = 0.4  # a second hit of the same rule costs less than the first


@dataclass
class Detection:
    findings: list[Finding]
    signals: list[Signal]
    link_checks: list[LinkCheck]


def _from_rule(rule: Rule, text: str, start: int, end: int) -> Finding:
    return Finding(
        rule_id=rule.id, dimension=rule.dimension, category=DIMENSION_LABELS[rule.dimension],
        severity=rule.severity, status=rule.status, title=rule.title, tactic=rule.tactic, why=rule.why,
        consumer_explanation=rule.consumer, question=rule.question, phrase=text[start:end], start=start, end=end,
        points=rule.weight, critical=rule.critical,
    )


def _match_rules(norm: str, text: str) -> list[tuple[bool, Finding]]:
    candidates = []
    for rule in RULES:
        for pattern in rule.compiled:
            for match in pattern.finditer(norm):
                start, end = trim_span(norm, match.start(), match.end())
                if start >= end or (rule.negatable and is_negated(norm, start)):
                    continue
                candidates.append((rule.generic, _from_rule(rule, text, start, end)))
    return candidates


def resolve_overlaps(candidates: list[tuple[bool, Finding]]) -> list[Finding]:
    """One finding per stretch of text: specific beats generic, then the more serious one wins."""
    ordered = sorted(candidates, key=lambda c: (
        c[0], -SEVERITY_RANK[c[1].severity], -c[1].points, -(c[1].end - c[1].start), c[1].start))
    kept: list[Finding] = []
    for _, finding in ordered:
        clash = next((k for k in kept if overlaps(k.start, k.end, finding.start, finding.end)), None)
        if clash is None:
            kept.append(finding)
        elif clash.tactic != finding.tactic and finding.title not in clash.also:
            clash.also.append(finding.title)
    return sorted(kept, key=lambda f: f.start)


def _discount_repeats(findings: list[Finding]) -> None:
    seen: set[str] = set()
    for finding in findings:
        if finding.rule_id in seen:
            finding.points = round(finding.points * REPEAT_FACTOR, 1)
            finding.also.append("Repeated in the same ad")
        seen.add(finding.rule_id)


def _ad_level(dimension, rule_id, severity, title, tactic, why, consumer, question, phrase, points) -> Finding:
    return Finding(
        rule_id=rule_id, dimension=dimension, category=DIMENSION_LABELS[dimension], severity=severity,
        status="suspicious", title=title, tactic=tactic, why=why, consumer_explanation=consumer,
        question=question, phrase=phrase, points=points,
    )


def _combined_effects(findings: list[Finding], norm: str) -> list[Finding]:
    """Problems that only appear when two parts of the ad are read together."""
    by_rule: dict[str, Finding] = {}
    for finding in findings:
        by_rule.setdefault(finding.rule_id, finding)

    def first(*rule_ids):
        return next((by_rule[r] for r in rule_ids if r in by_rule), None)

    def quote(*items):
        return " + ".join(f'"{item}"' for item in items)

    combined = []
    urgency = [f for f in findings if f.dimension == "urgency"]
    if len(urgency) >= 3:
        combined.append(_ad_level(
            "urgency", "urgency.stacked", "high", "Several pressure tactics stacked together", "Stacked pressure",
            f"The ad uses {len(urgency)} separate urgency or scarcity messages.",
            "Piling up deadlines and shortages is meant to stop you from comparing or thinking it over.",
            "If I come back tomorrow, what will the price and stock be?",
            quote(*[f.phrase for f in urgency[:3]]), 20))

    guarantee = first("quality.guaranteed_results", "quality.guaranteed_returns",
                      "quality.lifetime_warranty", "quality.guarantee_generic")
    fine_print = first("quality.results_vary", "price.conditions_apply")
    if guarantee and fine_print:
        combined.append(_ad_level(
            "quality", "quality.guarantee_fine_print", "medium", "Guarantee is limited by fine print", "Fine print",
            "A bold guarantee appears alongside a disclaimer or unstated conditions.",
            "The promise may be much narrower than it sounds.",
            "Which conditions can cancel this guarantee?", quote(guarantee.phrase, fine_print.phrase), 20))

    charges = first("price.extra_charges", "price.auto_renew")
    free_item = re.search(r"\bfree\b(?!\s*(?:home\s+)?(?:delivery|shipping|returns?|installation|support|trial))",
                          norm, re.IGNORECASE)
    if charges and free_item:
        combined.append(_ad_level(
            "price", "price.free_but_paid", "medium", "A 'free' offer that still costs money", "Hidden condition",
            "The ad promotes something as free but also lists charges.",
            "Add up everything you would pay before calling it free.",
            "What is the total I pay to receive the free item?", quote("free", charges.phrase), 20))

    no_hidden = re.search(r"\bno\s+(?:hidden|extra|additional)\s+(?:charges?|costs?|fees?)\b", norm, re.IGNORECASE)
    if charges and no_hidden:
        combined.append(_ad_level(
            "price", "price.contradiction", "high", "'No hidden charges' conflicts with listed fees", "Hidden condition",
            "The ad says there are no extra charges and then lists some.",
            "The ad contradicts itself. Get the final total in writing.",
            "Exactly which charges will be on my bill?", quote(no_hidden[0], charges.phrase), 40))

    money_back, no_refund = first("quality.money_back"), first("price.no_refund")
    if money_back and no_refund:
        combined.append(_ad_level(
            "price", "price.refund_contradiction", "high", "Money-back promise conflicts with a no-refund term",
            "Hidden condition", "The ad offers money back and also rules out refunds.",
            "Do not count on getting your money back.", "Which applies, the money-back promise or 'no refunds'?",
            quote(money_back.phrase, no_refund.phrase), 40))
    return combined


def _reference_numbers_soften_certifications(findings: list[Finding], signals: list[Signal]) -> None:
    if any(s.title == "Reference number you can look up" for s in signals):
        for finding in findings:
            if finding.rule_id == "quality.certification":
                finding.points = 5
                finding.also.append("A reference number is supplied: check it on the official register")


def _signals(norm: str, text: str, findings: list[Finding], price_signals: list[Signal]) -> list[Signal]:
    taken = [(f.start, f.end) for f in findings if f.start is not None]
    signals: list[Signal] = []

    def add(signal: Signal) -> None:
        if not any(overlaps(a, b, signal.start, signal.end) for a, b in taken):
            signals.append(signal)
            taken.append((signal.start, signal.end))

    for signal in price_signals:
        add(signal)
    for title, note, pattern in SIGNAL_PATTERNS:
        for match in re.finditer(pattern, norm, re.IGNORECASE):
            start, end = trim_span(norm, match.start(), match.end())
            add(Signal(kind="disclosed", title=title, note=note, phrase=text[start:end], start=start, end=end))
    return sorted(signals, key=lambda s: s.start)


def detect(text: str) -> Detection:
    norm = normalize(text)
    candidates = _match_rules(norm, text)
    price_findings, price_signals = analyze_prices(norm, text)
    link_findings, link_checks = analyze_links(text)
    candidates += [(False, finding) for finding in price_findings]
    candidates += [(False, finding) for finding in link_findings]
    findings = resolve_overlaps(candidates)
    _discount_repeats(findings)
    signals = _signals(norm, text, findings, price_signals)
    _reference_numbers_soften_certifications(findings, signals)
    findings += _combined_effects(findings, norm)
    for number, signal in enumerate(signals, 1):
        signal.id = f"s{number}"
    return Detection(findings=assign_ids(findings), signals=signals, link_checks=link_checks)


def assign_ids(findings: list[Finding]) -> list[Finding]:
    """Order of appearance, ad-level findings last."""
    findings.sort(key=lambda f: (f.start is None, f.start or 0))
    for number, finding in enumerate(findings, 1):
        finding.id = f"f{number}"
    return findings
