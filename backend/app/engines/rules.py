"""Deterministic rule catalogue.

Every rule is plain data: what to match, how much it costs and how to explain it
to a shopper. A new rule added here is automatically scored, highlighted, put on
the timeline and used in the advisory. Price arithmetic lives in price_analyzer.py.
"""
from app.models.rule import Rule

CUR = r"(?:₹|rs\.?|inr|us\$|\$|€|£)"
AMT = r"\d+(?:,\d{2,3})*(?:\.\d{1,2})?"
MONTHS = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"

# --------------------------------------------------------------------------- #
# Scarcity & urgency
# --------------------------------------------------------------------------- #
URGENCY_RULES = [
    Rule(
        id="urgency.deadline_minutes", dimension="urgency", severity="high",
        title="Deadline measured in minutes", tactic="Time pressure",
        why="A deadline of a few minutes leaves no time to compare prices or read conditions. "
            "Timers like this often restart when the page is reloaded.",
        consumer="The ad wants you to decide right now. A real offer can tell you the exact date and time it ends.",
        question="What exact date and time does this offer end, and what will the price be afterwards?",
        patterns=(
            r"\b(?:(?:offer|sale|deal|price|discount)\s+)?(?:ends?|expir(?:es?|ing)|closes?|closing|valid)\s+"
            r"(?:in|for|within)\s+(?:the\s+next\s+)?(?:just\s+|only\s+)?\d+\s*(?:minutes?|mins?|seconds?|secs?)\b",
            r"\b(?:only\s+|just\s+)?\d+\s*(?:minutes?|mins?|seconds?)\s+(?:left|remaining|to\s+go)\b",
            r"\bnext\s+\d+\s*(?:minutes?|mins?)\s+only\b",
        ),
    ),
    Rule(
        id="urgency.countdown", dimension="urgency", severity="high",
        title="Countdown timer", tactic="Time pressure",
        why="A running countdown pushes you to act before thinking. A timer printed in an ad proves nothing "
            "about when the offer really ends.",
        consumer="The clock is there to hurry you. Check whether it starts again when you come back later.",
        question="Does this timer reset for each visitor, or is there one fixed end time?",
        patterns=(
            r"(?:\b(?:(?:offer|sale|deal)\s+)?(?:ends?|expir(?:es?|ing)|closes?)\s+in\s*:?\s*"
            r"|\b(?:time\s+left|hurry)\s*:?\s*|[⏰⏳⌛]\ufe0f?\s*)\d{1,2}\s?:\s?[0-5]\d(?:\s?:\s?[0-5]\d)?",
            r"\b\d{1,2}:[0-5]\d:[0-5]\d\b",
        ),
    ),
    Rule(
        id="urgency.deadline_hours", dimension="urgency", severity="medium",
        title="Deadline measured in hours", tactic="Time pressure",
        why="A very short window discourages comparison shopping.",
        consumer="You are being given only hours to decide.",
        question="When exactly does this offer end, and has it run before?",
        patterns=(
            r"\b(?:(?:offer|sale|deal|price|discount)\s+)?(?:ends?|expir(?:es?|ing)|closes?|valid)\s+"
            r"(?:in|for|within)\s+(?:the\s+next\s+)?(?:just\s+|only\s+)?\d+\s*(?:hours?|hrs?)\b",
            r"\b(?:only|just)\s+\d+\s*(?:hours?|hrs?)\s+(?:left|remaining|to\s+go)\b",
            r"\b\d+\s*[- ]?(?:hours?|hrs?)\s+only\b",
        ),
    ),
    Rule(
        id="urgency.deadline_days", dimension="urgency", severity="verify", status="unverified", points=10,
        title="Countdown in days", tactic="Time pressure",
        why="The ad gives a number of days left but no end date.",
        consumer="Ask for the actual date the offer ends.",
        question="On which date does this offer end?",
        patterns=(
            r"\b(?:(?:offer|sale|deal)\s+)?ends?\s+in\s+(?:just\s+|only\s+)?\d+\s*days?\b",
            r"\b(?:only|just)\s+\d+\s*days?\s+(?:left|remaining|to\s+go)\b",
        ),
    ),
    Rule(
        id="urgency.today_only", dimension="urgency", severity="medium", status="unverified",
        title="Same-day deadline", tactic="Time pressure",
        why="'Today only' offers are sometimes repeated every day. The ad alone cannot show whether this one is real.",
        consumer="It may be true, but do not pay just because of the deadline.",
        question="What is the calendar date this offer ends, and what is the price tomorrow?",
        patterns=(
            r"\b(?:today|tonight)\s+only\b",
            r"\bonly\s+(?:for\s+)?(?:today|tonight)\b",
            r"\b(?:(?:offer|sale|deal)\s+)?ends?\s+(?:tonight|today|at\s+midnight|midnight)\b",
            r"\blast\s+day\b",
            r"\b(?:till|until|before)\s+midnight(?:\s+(?:tonight|today))?\b",
            r"\bsirf\s+aaj\b",
        ),
    ),
    Rule(
        id="urgency.last_chance", dimension="urgency", severity="medium",
        title="'Last chance' framing", tactic="Fear of missing out",
        why="Telling shoppers they will never get another chance is a classic pressure technique.",
        consumer="Sales usually come back. Missing this one is rarely as costly as the ad suggests.",
        question="Will this product or price really never be offered again?",
        patterns=(
            r"\b(?:last|final)\s+(?:chance|call|opportunity)(?:\s+(?:ever\s+)?to\s+(?:buy|order|grab|book|save|get))?\b",
            r"\bfinal\s+(?:hours?|few\s+hours)\b",
            r"\bnow\s+or\s+never\b",
            r"\b(?:price|offer)\s+(?:will\s+)?never\s+(?:be\s+)?(?:repeat(?:ed)?|again)\b",
        ),
    ),
    Rule(
        id="urgency.pressure_words", dimension="urgency", severity="medium",
        title="Pushy call to act immediately", tactic="Pressure language",
        why="Words that rush you add no information about the product. Their job is to shorten your thinking time.",
        consumer="This wording is designed to make you hurry.",
        question="Is there any real reason I need to buy immediately?",
        patterns=(
            r"\bhurry(?:[\s,!\-]+hurry)*(?:\s+up)?\b",
            r"\bact\s+(?:now|fast|quickly)\b",
            r"\bdon'?t\s+(?:miss(?:\s+(?:out|this|it))?|wait|delay)\b",
            r"\bbefore\s+(?:it'?s|they'?re|stocks?)\s+(?:are\s+)?(?:gone|too\s+late|sold\s+out|runs?\s+out)\b",
            r"\b(?:rush|grab)\s+(?:now|fast|yours\s+now)\b",
            r"\bjaldi\s+(?:karo|karein|kijiye|kare)\b",
            r"\bbefore\s+(?:the\s+)?prices?\s+(?:increases?|go(?:es)?\s+up|rises?|hikes?)\b",
        ),
    ),
    Rule(
        id="urgency.limited_time", dimension="urgency", severity="verify", status="unverified", points=15,
        title="Undated 'limited time' claim", tactic="Time pressure",
        why="The ad says time is limited but does not say when the limit is.",
        consumer="Ask for the end date. Without one, 'limited time' can mean anything.",
        question="Until which date is this limited-time offer valid?",
        patterns=(
            r"\blimited[\s\-]+(?:time|period)(?:[\s\-]+(?:offer|deal|sale|only))?\b",
            r"\bfor\s+a\s+(?:limited|short)\s+(?:time|period)(?:\s+only)?\b",
            r"\b(?:(?:offer|sale|deal)\s+)?(?:ending|closing|ends|expires)\s+(?:very\s+)?soon\b",
        ),
    ),
    Rule(
        id="urgency.stock_count", dimension="urgency", severity="medium", status="unverified", points=45,
        title="Very low stock count", tactic="Scarcity pressure",
        why="The number cannot be checked from the ad. Invented or permanent 'only a few left' counters are "
            "a well-known pressure pattern.",
        consumer="It might be true, but you have no way to tell from the ad. Do not let the number rush you.",
        question="How many units are actually in stock, and when will it be restocked?",
        patterns=(
            r"\b(?:only|just|last)\s+\d{1,3}\s*(?:items?|units?|pieces?|pcs|seats?|slots?|spots?|rooms?|packs?|bottles?|pairs?|copies)?"
            r"\s*(?:left|remaining|available|in\s+stock)(?:\s+in\s+stock)?\b",
            r"\b\d{1,3}\s+(?:items?|units?|pieces?|pcs|seats?|slots?|spots?)\s+(?:left|remaining)\b",
            r"\blast\s+\d{1,3}\s+(?:items?|units?|pieces?|pcs|pairs?)\b",
        ),
    ),
    Rule(
        id="urgency.stock_vague", dimension="urgency", severity="medium", status="unverified", points=30,
        title="Vague 'limited stock' claim", tactic="Scarcity pressure",
        why="No quantity is given, so the claim cannot be checked.",
        consumer="'Selling fast' and 'limited stock' can be said about almost anything.",
        question="How much stock is left?",
        patterns=(
            r"\b(?:very\s+)?(?:limited|few)\s+(?:stocks?|units?|seats?|slots?|pieces?|quantit(?:y|ies))"
            r"(?:\s+(?:left|available|only|remaining))?\b",
            r"\b(?:only\s+)?(?:a\s+)?few\s+(?:items?\s+)?left\b",
            r"\b(?:selling|going)\s+(?:out\s+)?(?:fast|quickly)\b",
            r"\b(?:almost|nearly)\s+(?:sold\s+out|gone)\b",
            r"\bstocks?\s+(?:are\s+)?running\s+(?:out|low)\b",
            r"\bsold\s+out\s+soon\b",
        ),
    ),
    Rule(
        id="urgency.while_stocks_last", dimension="urgency", severity="verify", status="unverified",
        title="'While stocks last'", tactic="Scarcity pressure",
        why="A common condition, but it gives no idea of how much stock exists.",
        consumer="Usually harmless. Check availability before paying.",
        question="Is the item in stock now, and what happens to my money if it runs out?",
        patterns=(r"\b(?:while|till|until)\s+(?:the\s+)?stocks?\s+lasts?\b",),
    ),
    Rule(
        id="urgency.social_pressure", dimension="urgency", severity="medium", status="unverified", points=30,
        title="Live crowd pressure", tactic="Social proof",
        why="Live viewer or buyer counts cannot be checked and are sometimes generated at random.",
        consumer="Other people looking at it says nothing about whether it is a good deal for you.",
        question="Where does this viewer or buyer number come from?",
        patterns=(
            r"\b\d[\d,]{0,15}\+?\s+(?:people|others|shoppers|users|customers)\s+(?:are\s+)?"
            r"(?:viewing|watching|looking\s+at|checking\s+out|have\s+this\s+in\s+(?:their\s+)?carts?)"
            r"(?:\s+(?:this|it))?(?:\s+(?:right\s+)?now)?\b",
            r"\b\d[\d,]{0,15}\+?\s+(?:people|others|shoppers|users|customers)\s+(?:have\s+)?"
            r"(?:bought|ordered|booked|purchased)\b[^.!?\n]{0,25}\b(?:hour|hours|minutes?|today)\b",
            r"\bsomeone\s+(?:in|from)\s+\w+\s+just\s+(?:bought|ordered|booked)\b",
        ),
    ),
    Rule(
        id="urgency.first_n", dimension="urgency", severity="medium", status="unverified", points=30,
        title="Reward only for the first buyers", tactic="Scarcity pressure",
        why="You cannot know how many people have already claimed it.",
        consumer="You may rush to pay and still not qualify.",
        question="How will I know whether I am among the first buyers before I pay?",
        patterns=(
            r"\b(?:for\s+)?(?:the\s+)?first\s+\d[\d,]{0,15}\s+"
            r"(?:customers?|buyers?|orders?|users?|people|callers?|registrations?)(?:\s+only)?\b",
        ),
    ),
    Rule(
        id="urgency.limited_edition", dimension="urgency", severity="verify", status="unverified", points=8,
        title="'Limited edition' claim", tactic="Scarcity pressure",
        why="The size of the edition is not stated.",
        consumer="Ask how limited it really is.",
        question="How many units are in this edition?",
        patterns=(r"\blimited\s+edition\b",),
    ),
]

# --------------------------------------------------------------------------- #
# Price, discounts and conditions
# --------------------------------------------------------------------------- #
PRICE_RULES = [
    Rule(
        id="price.conditions_apply", dimension="price", severity="verify", status="unverified", points=8,
        title="Conditions not shown in the ad", tactic="Fine print",
        why="Important limits may sit in terms that the ad does not show.",
        consumer="Read the full terms before assuming you qualify for this offer.",
        question="Can you show me the full terms and conditions for this offer?",
        patterns=(r"(?:\*\s{0,2})?\b(?:t\s?&\s?cs?|terms?\s*(?:and|&)\s*conditions?|terms|conditions)\s+(?:apply|applied|applicable)\b\*?",),
    ),
    Rule(
        id="price.extra_charges", dimension="price", severity="medium",
        title="Extra charges on top of the price", tactic="Drip pricing",
        why="Charges listed separately make the headline price lower than what you will actually pay.",
        consumer="The big number is not your final bill.",
        question="What is the total amount I will pay, including delivery, taxes and all fees?",
        patterns=(
            r"\b(?:delivery|shipping|handling|installation|packing|packaging|processing|convenience|platform|"
            r"registration|activation|service)(?:\s*(?:&|and)\s*(?:delivery|shipping|handling|packing))?\s+"
            r"(?:charges?|fees?|costs?)\s+(?:are\s+)?(?:extra|additional|apply|applicable|separate(?:ly)?)\b",
            r"(?:\+|\bplus\b)\s*(?:delivery|shipping|handling|gst|tax(?:es)?|installation)(?:\s+(?:charges?|fees?|extra))?\b",
            r"\b(?:gst|tax(?:es)?|vat)\s+(?:is\s+)?(?:extra|additional|as\s+applicable)\b",
            r"\b(?:excluding|exclusive\s+of|excl\.?)\s+(?:of\s+)?(?:gst|tax(?:es)?|vat|delivery|shipping)\b",
            r"\b(?:just\s+|only\s+)?pay\s+(?:only\s+|just\s+)?(?:" + CUR + r"\s?" + AMT + r"\s+)?(?:for\s+)?"
            r"(?:delivery|shipping|handling|processing|postage)"
            r"(?:\s*(?:&|and)\s*(?:delivery|shipping|handling|processing))?(?:\s+(?:charges?|fees?))?\b",
            r"\b(?:delivery|shipping|handling|processing|registration|activation)"
            r"(?:\s*(?:&|and)\s*(?:delivery|shipping|handling))?\s+(?:charges?|fees?)\s*(?::|of|@)?\s*"
            + CUR + r"\s?" + AMT + r"(?:\s+(?:extra|additional))?",
        ),
    ),
    Rule(
        id="price.free_with_asterisk", dimension="price", severity="medium",
        title="'Free' with strings attached", tactic="Hidden condition",
        why="An asterisk next to 'free' means there is a condition, and often a cost.",
        consumer="Find out what you must pay or do to get the 'free' item.",
        question="What exactly do I have to pay or agree to in order to get it free?",
        patterns=(r"\bfree\s?\*", r"\*\s?free\b"),
    ),
    Rule(
        id="price.auto_renew", dimension="price", severity="high",
        title="Automatic paid renewal", tactic="Subscription trap",
        why="You can keep being charged unless you remember to cancel.",
        consumer="This may not be a one-time payment.",
        question="How do I cancel, and on what date will I first be charged again?",
        patterns=(
            r"\bauto[\s\-]?renew(?:s|al|ed|ing)?\b(?:\s+(?:at|for)\s+" + CUR + r"\s?" + AMT
            + r"(?:\s*(?:/|per|every)\s*(?:month|mo|year|week))?)?",
            r"\b(?:then|after\s+(?:the\s+)?(?:free\s+)?trial)\b[^.!?\n]{0,30}" + CUR + r"\s?" + AMT
            + r"\s*(?:/|per|every|a)\s*(?:month|mo|year|week)\b",
            r"\bbilled\s+(?:monthly|annually|yearly|weekly)\b",
            r"\bsubscription\s+(?:starts|begins|required|is\s+mandatory)\b",
        ),
    ),
    Rule(
        id="price.no_refund", dimension="price", severity="medium", points=30, negatable=False,
        title="No returns or refunds", tactic="Restrictive term",
        why="You may have no way to get your money back if the product disappoints.",
        consumer="Be very sure before paying, because you may be stuck with it.",
        question="What happens if the product is damaged, fake or not as described?",
        patterns=(
            r"\bno\s+(?:returns?|refunds?|exchanges?)(?:\s*(?:,|/|or|and|&)\s*(?:no\s+)?(?:returns?|refunds?|exchanges?))*\b",
            r"\bnon[\s\-]?refundable\b",
            r"\ball\s+sales\s+(?:are\s+)?final\b",
        ),
    ),
    Rule(
        id="price.advance_payment_scam", dimension="price", severity="high",
        title="Advance payment before delivery/inspection", tactic="Payment trap",
        why="Scammers often ask for money before you can see the item or receive it.",
        consumer="Do not pay in advance to an unknown seller. For marketplace listings, inspect first and pay only through a safe, verified method.",
        question="Can I inspect the item and pay only after delivery/verification through an official channel?",
        patterns=(
            r"\b(?:pay|send|transfer)\s+(?:full|some|a\s+)?(?:advance|token|booking|deposit)\b",
            r"\b(?:advance|token)\s+(?:payment|required|needed)\b",
            r"\bpay\s+before\s+(?:delivery|inspection|meeting)\b",
            r"\b(?:shipping|courier|delivery|parcel|registration|customs?)\s+(?:fee|charge|charges)\s+(?:first|before)\b",
            r"\bpay\s+(?:shipping|courier|delivery|registration)\s+(?:fee|charge)\b",
        ),
    ),
    Rule(
        id="price.upi_qr_request", dimension="price", severity="high",
        title="UPI/QR/card details requested", tactic="Payment trap",
        why="Requests to pay via UPI/QR/card details outside a trusted checkout can be used for fraud.",
        consumer="Do not share UPI PIN/OTP/card details or scan unknown QR codes to receive money.",
        question="Can I pay using a trusted platform checkout or cash on delivery after inspection?",
        patterns=(
            r"\b(?:scan|send\s+(?:to|on))\s+(?:this\s+)?(?:qr|upi)\b",
            r"\b(?:share|send)\s+(?:your\s+)?(?:upi\s*id|upi|qr\s*code|gpay|phonepe|paytm)\b",
            r"\bpay\s+(?:via|through)\s+(?:upi|qr|gpay|phonepe|paytm)\b",
        ),
    ),
    Rule(
        id="price.otp_request", dimension="price", severity="high", negatable=False,
        title="OTP/code/PIN requested", tactic="Account/payment trap",
        why="Legitimate buyers/sellers do not need your OTP, UPI PIN, or verification code.",
        consumer="Never share OTP, UPI PIN, CVV, or verification codes. This is a common scam signal.",
        question="Why do you need an OTP/code/PIN? (A legitimate transaction should not require this.)",
        patterns=(
            r"\b(?:share|send|tell|give)\s+(?:me\s+)?(?:the\s+)?(?:otp|one\s*time\s+password|verification\s+code|code|pin|upi\s*pin|cvv)\b",
            r"\b(?:otp|verification\s+code|upi\s*pin)\s+(?:required|needed|share)\b",
        ),
    ),
    Rule(
        id="quality.off_platform_contact", dimension="quality", severity="medium",
        title="Move conversation off-platform", tactic="Evasion tactic",
        why="Scammers move chats to WhatsApp/Telegram/phone to avoid platform monitoring and protections.",
        consumer="Keep communication on the marketplace platform and avoid off-platform payment/contact until verified.",
        question="Can we keep the full conversation and transaction on the official platform?",
        patterns=(
            r"\b(?:contact|message|call|whatsapp|telegram)\s+(?:me\s+)?(?:on|at)\s+(?:whatsapp|telegram|\+?\d[\d\s\-]{7,})\b",
            r"\b(?:move|continue)\s+(?:to|on)\s+(?:whatsapp|telegram)\b",
            r"\bwhatsapp\s+me\b",
        ),
    ),
    Rule(
        id="quality.refund_code_scam", dimension="quality", severity="high", negatable=False,
        title="Refund/receive-money code request", tactic="Payment scam",
        why="Codes/QR 'to receive money' or 'refund' can trick you into approving a debit.",
        consumer="Do not enter codes or approve collect requests to receive a refund/payment.",
        question="Can you use the platform's official refund flow instead of a code/QR?",
        patterns=(
            r"\b(?:enter|share|tell)\s+(?:this\s+)?(?:code|otp)\s+(?:to\s+)?(?:receive|get)\s+(?:money|refund|payment)\b",
            r"\b(?:scan|approve)\s+(?:this\s+)?(?:qr|request)\s+(?:to\s+)?(?:receive|get)\s+(?:refund|money|payment)\b",
            r"\bcollect\s+request\b",
        ),
    ),
    Rule(
        id="price.conditional_price", dimension="price", severity="medium", points=30,
        title="Headline price depends on cashback or exchange", tactic="Drip pricing",
        why="You pay more at checkout than the advertised 'effective' price, and the benefit may come later or not at all.",
        consumer="Look at what leaves your account today.",
        question="How much do I pay today, before any cashback or exchange value?",
        patterns=(
            r"\b(?:effective\s+price|after\s+(?:\w+\s+)?(?:cashback|exchange(?:\s+bonus)?|bank\s+offer|coupon)|"
            r"with\s+exchange|including\s+cashback)\b",
        ),
    ),
    Rule(
        id="price.starting_from", dimension="price", severity="verify", status="unverified",
        title="'Starting from' price", tactic="Bait pricing",
        why="Only the cheapest version may cost this much.",
        consumer="The model you want could be much more expensive.",
        question="What is the price of the exact model or size I want?",
        patterns=(
            r"\b(?:prices?\s+)?(?:starting|starts?)\s+(?:from|at|@)\s*(?:just\s+|only\s+)?" + CUR + r"\s?" + AMT + r"(?:\s?(?:lakhs?|crores?|k)\b)?\*?",
        ),
    ),
    Rule(
        id="price.eligibility_limit", dimension="price", severity="verify", status="unverified", points=8,
        title="Offer limited to some items or buyers", tactic="Hidden condition",
        why="The offer applies only if a condition is met.",
        consumer="Check that your item and order actually qualify.",
        question="Does the offer apply to the exact item and amount I plan to buy?",
        patterns=(
            r"\b(?:on\s+)?(?:selected|select)\s+(?:items?|products?|models?|styles?|cards?|sizes?|stores?)(?:\s+only)?\b",
            r"\bmin(?:imum|\.)?\s+(?:purchase|order|cart\s+value|spend)(?:\s+(?:of\s+)?" + CUR + r"\s?" + AMT + r")?",
            r"\bon\s+(?:all\s+)?(?:orders?|purchases?|shopping)\s+(?:above|over)\s+" + CUR + r"\s?" + AMT,
            r"\b(?:for\s+)?(?:first|new)[\s\-](?:time\s+)?(?:order|users?|customers?|buyers?)\s+only\b",
        ),
    ),
    Rule(
        id="price.risky_payment", dimension="price", severity="medium", negatable=False,
        title="Payment method with little protection", tactic="Payment risk",
        why="Advance-only, gift-card or crypto payments are very hard to reverse.",
        consumer="If something goes wrong you may not be able to recover your money.",
        question="Can I pay on delivery or by a method that lets me dispute the charge?",
        patterns=(
            r"\b(?:advance\s+payment(?:\s+only)?|pay\s+(?:full\s+amount\s+)?(?:in\s+)?advance|"
            r"full\s+payment\s+(?:in\s+)?advance|no\s+(?:cod|cash\s+on\s+delivery)|prepaid\s+(?:orders?\s+)?only)\b",
            r"\b(?:upi|bank\s+transfer)\s+(?:payments?\s+)?only\b",
            r"\b(?:pay|send\s+money)\s+(?:only\s+)?(?:via|through|using|by|in)\s+(?:gift\s?cards?|crypto(?:currency)?|bitcoin|usdt)\b",
        ),
    ),
    Rule(
        id="price.lowest_price", dimension="price", severity="verify", status="unverified",
        title="Unproven 'lowest price' claim", tactic="Price anchoring",
        why="No comparison is shown to support it.",
        consumer="Compare with other sellers yourself.",
        question="Which sellers did you compare with, and on what date?",
        patterns=(
            r"\b(?:lowest|best|cheapest)\s+prices?(?:\s+(?:ever|guaranteed|online|in\s+(?:india|town|the\s+(?:market|world|city))))?\b",
            r"\bprice[\s\-]match\s+guarantee\b",
        ),
    ),
    Rule(
        id="price.bogo", dimension="price", severity="verify", status="unverified", points=8,
        title="Buy-one-get-one offer", tactic="Price framing",
        why="The single-item price is sometimes raised before a bundle offer.",
        consumer="Check what one item normally costs.",
        question="What did a single item cost before this offer?",
        patterns=(r"\bbuy\s+(?:\d+|one)\s*,?\s*get\s+(?:\d+|one)(?:\s+free)?\b", r"\bbogo\b"),
    ),
]

# --------------------------------------------------------------------------- #
# Quality, health, guarantee and testimonial claims
# --------------------------------------------------------------------------- #
QUALITY_RULES = [
    Rule(
        id="quality.cure_claim", dimension="quality", severity="high", points=70, critical=True,
        title="Claims to cure a disease", tactic="Miracle promise",
        why="Promising to cure a serious condition is an extraordinary medical claim that an ad cannot support.",
        consumer="Do not rely on this product to treat any illness, and do not stop prescribed medicine.",
        question="Which regulator approved this claim, and where is the published clinical trial?",
        patterns=(
            r"\b(?:cures?|curing|reverses?|eliminates?|eradicates?|heals?)\s+(?:your\s+)?(?:all\s+)?(?:types?\s+of\s+)?"
            r"(?:type[\s\-]?[12]\s+)?(?:diabetes|cancer|arthritis|thyroid|asthma|blood\s+pressure|hypertension|bp|"
            r"heart\s+(?:disease|problems?|blockage)|kidney\s+(?:stones?|disease|failure)|covid(?:[\s\-]?19)?|hiv|aids|"
            r"psoriasis|obesity|paralysis|epilepsy|infertility|piles)\b"
            r"(?:[^.!?\n]{0,30}?\b(?:permanently|completely|forever|in\s+\d+\s+(?:days?|weeks?)))?",
            r"\b(?:cures?|reverses?)\s+sugar\b(?!\s+cravings)",
            r"\bpermanent\s+cure\b(?:\s+(?:for|of)\s+\w+)?",
            r"\b(?:diabetes|cancer|arthritis|thyroid|asthma|sugar)[\s\-](?:cure|free\s+(?:life|forever|in\s+\d+\s+days))\b",
        ),
    ),
    Rule(
        id="quality.rapid_weight_loss", dimension="quality", severity="high", points=70, critical=True,
        title="Extreme weight-loss promise", tactic="Miracle promise",
        why="Large weight or inch loss in days is not a credible promise for any over-the-counter product, "
            "and attempting it can be unsafe.",
        consumer="Treat this promise with great caution and speak to a doctor first.",
        question="What independent study shows this result, and what are the health risks?",
        patterns=(
            r"\b(?:lose|lost|shed|drop|burn|cut|reduce)\s+(?:up\s?to\s+)?\d+\s*(?:kg|kgs|kilos?|kilograms?|pounds?|lbs?|inches?)\b"
            r"[^.!?\n]{0,30}?\b(?:in\s+(?:just\s+|only\s+)?(?:\d+|one|two|a)\s*(?:days?|weeks?)|overnight)\b",
            r"\b(?:lose|shed|burns?|melts?)\s+(?:your\s+)?(?:belly\s+)?(?:fat|weight)\s+"
            r"(?:while\s+you\s+sleep|without\s+(?:any\s+)?(?:diet(?:ing)?|exercise|gym))\b",
        ),
    ),
    Rule(
        id="quality.rapid_body_change", dimension="quality", severity="high", points=70, critical=True,
        title="Timed body-change promise", tactic="Miracle promise",
        why="A visible change to skin, hair or height is promised within a set number of days. Bodies differ, "
            "and an ad cannot support a fixed timetable like this.",
        consumer="Do not expect this result on schedule. Ask a doctor or dermatologist before using the product.",
        question="Which independent study shows this change in this many days, and on how many people?",
        patterns=(
            r"\b(?:fair(?:ness|er)?|whit(?:e|er|ening)|glowing|flawless|younger|spotless|wrinkle[\s\-]free|pimple[\s\-]free)\s+"
            r"(?:skin\s+|complexion\s+|face\s+)?(?:in|within)\s+(?:just\s+|only\s+)?\d+\s*(?:days?|weeks?)\b",
            r"\b(?:hair\s+(?:re)?growth|regrows?\s+(?:your\s+)?hair|new\s+hair|grow\s+taller|(?:increases?|gain)\s+(?:your\s+)?height)\b"
            r"[^.!?\n]{0,25}?\b(?:in|within)\s+(?:just\s+|only\s+)?\d+\s*(?:days?|weeks?)\b",
        ),
    ),
    Rule(
        id="quality.no_effort", dimension="quality", severity="high", points=50, negatable=False,
        title="Results with no effort", tactic="Miracle promise",
        why="Claims of body changes without diet or exercise are a typical sign of exaggerated advertising.",
        consumer="If it sounds too easy, ask for proof.",
        question="What evidence shows it works without any change in diet or activity?",
        patterns=(
            r"\bwithout\s+(?:any\s+)?(?:diet(?:ing)?|exercise|workout|gym)(?:\s*(?:or|and|&|,|/)\s*(?:any\s+)?(?:diet(?:ing)?|exercise|workout|gym))*\b",
            r"\bno\s+(?:diet(?:ing)?|exercise|gym|workout)(?:\s*(?:,|or|and|&)?\s*no\s+(?:diet(?:ing)?|exercise|gym|workout))*\s+(?:needed|required)\b",
        ),
    ),
    Rule(
        id="quality.miracle", dimension="quality", severity="high", points=50,
        title="'Miracle' language", tactic="Miracle promise",
        why="Words like 'miracle' and 'magic' replace evidence with excitement.",
        consumer="No product is a miracle. Look for facts instead.",
        question="What does the product actually contain, and what has been tested?",
        patterns=(
            r"\bmirac(?:le|ulous)(?:[\s\-]+(?:cure|results?|formula|remedy|product|solution|capsules?|oil|cream|drink|pill))?\b",
            r"\bmagic(?:al)?\s+(?:cure|results?|formula|remedy|pill|solution|potion)\b",
            r"\b(?:doctors?|dermatologists?)\s+hate\b",
        ),
    ),
    Rule(
        id="quality.secret_formula", dimension="quality", severity="medium", status="unverified", points=25,
        title="'Secret' formula claim", tactic="Mystery appeal",
        why="A secret ingredient cannot be checked for safety or effect.",
        consumer="You should know what you are buying.",
        question="Can you share the full ingredient list?",
        patterns=(r"\bsecret\s+(?:formula|remedy|ingredient|method|technique)\b",),
    ),
    Rule(
        id="quality.instant_results", dimension="quality", severity="medium",
        title="Unrealistically fast results", tactic="Miracle promise",
        why="Very fast results are claimed without any supporting evidence.",
        consumer="Expect real changes to take longer than ads promise.",
        question="What share of buyers see this result in that time, and how was it measured?",
        patterns=(
            r"\b(?:instant|immediate|overnight)\s+(?:results?|relief|fairness|glow|weight\s+loss|cure|growth)\b",
            r"\bresults?\s+(?:in|within)\s+(?:just\s+|only\s+)?\d+\s*(?:minutes?|hours?|days?)\b",
        ),
    ),
    Rule(
        id="quality.body_claim", dimension="quality", severity="medium", status="unverified", points=30,
        title="Unsupported health or body claim", tactic="Health claim",
        why="A health effect is stated without evidence.",
        consumer="Ask for proof before relying on a health benefit.",
        question="What evidence supports this health benefit?",
        patterns=(
            r"\b(?:boosts?\s+(?:your\s+)?immunity|anti[\s\-]?a(?:ge|g)ing|detox(?:ifies|ification)?|(?:burns?|melts?)\s+(?:belly\s+)?fat|"
            r"hair\s+(?:re)?growth|regrows?\s+hair|(?:increases?|grow)\s+(?:your\s+)?height|boosts?\s+(?:brain\s+power|memory|stamina|metabolism))\b",
        ),
    ),
    Rule(
        id="quality.guaranteed_results", dimension="quality", severity="high",
        title="Guaranteed results", tactic="Risk reversal",
        why="Results for a product or course differ between people, so a blanket guarantee needs clear written terms.",
        consumer="A guarantee is only as good as its written conditions.",
        question="What exactly is guaranteed, and how do I claim if it does not happen?",
        patterns=(
            r"(?:\b100\s?%\s*)?\bguaranteed\s+(?:results?|weight\s+loss|success|cure|relief|growth|admission|job|placement|selection|approval)\b",
            r"(?:\b100\s?%\s*)?\b(?:results?|success|weight\s+loss|job|placement|selection|approval)\s+(?:is\s+|are\s+)?(?:100\s?%\s*)?guaranteed\b",
            r"\b100\s?%\s*(?:results?|success|effective(?:ness)?|cure|placement|job\s+guarantee)\b",
        ),
    ),
    Rule(
        id="quality.guaranteed_returns", dimension="quality", severity="high", points=70, critical=True,
        title="Guaranteed money returns", tactic="Risk reversal",
        why="Promises of assured or risk-free earnings are a common feature of financial scams.",
        consumer="Real investments carry risk. Do not send money on the strength of this promise.",
        question="Are you registered with the financial regulator, and what is your registration number?",
        patterns=(
            r"\b(?:guaranteed|assured|risk[\s\-]?free)\s+(?:high\s+)?(?:(?:monthly|daily|weekly|annual)\s+)?"
            r"(?:returns?|income|profits?|earnings?)\b(?!\s+(?:within|policy|(?:&|and|or)\s+refunds?))(?:\s+of\s+\d+(?:\.\d+)?\s?%)?",
            r"\bdouble\s+your\s+(?:money|investment)\b",
            r"\b\d+(?:\.\d+)?\s?%\s+(?:guaranteed|assured)\s+returns?\b",
        ),
    ),
    Rule(
        id="quality.easy_income", dimension="quality", severity="medium",
        title="Easy-earnings promise", tactic="Income promise",
        why="Large, effortless earnings are claimed without explaining the work or the risk.",
        consumer="Never pay a fee to get a job or an earning opportunity without checking it first.",
        question="What work is required, and do I have to pay anything to start?",
        patterns=(
            r"\bearn\s+(?:up\s?to\s+)?" + CUR + r"\s?" + AMT + r"\+?\s*(?:lakhs?\s*)?(?:per|every|a|/)\s*(?:day|week|month)\b(?:\s+from\s+home)?",
            r"\bget\s+rich\s+quick(?:ly)?\b",
        ),
    ),
    Rule(
        id="quality.absolute_safety", dimension="quality", severity="high", points=50, negatable=False,
        title="Absolute safety claim", tactic="Risk reversal",
        why="Almost anything that has an effect can also have side effects, especially with other medicines.",
        consumer="Ask a doctor or pharmacist, particularly if you take other medicines.",
        question="Where is the safety testing data, and who should not use this product?",
        patterns=(
            r"\b(?:no|zero|without\s+(?:any\s+)?)\s*side[\s\-]?effects?\b",
            r"\b100\s?%\s*(?:safe|risk[\s\-]?free)\b",
            r"\bcompletely\s+safe\b",
        ),
    ),
    Rule(
        id="quality.risk_free", dimension="quality", severity="medium", status="unverified", points=20, generic=True,
        title="'Risk-free' claim", tactic="Risk reversal",
        why="The ad does not say who carries the cost if something goes wrong.",
        consumer="Read the refund terms to see what 'risk-free' really covers.",
        question="What do I get back, and what do I lose, if I cancel or return it?",
        patterns=(r"\brisk[\s\-]?free\b",),
    ),
    Rule(
        id="quality.guarantee_generic", dimension="quality", severity="medium", status="unverified", points=30,
        generic=True,
        title="Broad guarantee with no terms", tactic="Risk reversal",
        why="The word 'guarantee' is used without saying what happens if it fails.",
        consumer="Ask for the guarantee in writing.",
        question="Can you give me the guarantee terms in writing?",
        patterns=(
            r"\b(?:100\s?%\s*)?(?:satisfaction|quality|performance|original)\s+guarantee(?:d)?\b",
            r"\b100\s?%\s*guarantee(?:d)?\b",
            r"\bguaranteed\b",
        ),
    ),
    Rule(
        id="quality.lifetime_warranty", dimension="quality", severity="medium", status="unverified", points=30,
        title="'Lifetime' warranty", tactic="Risk reversal",
        why="'Lifetime' is often undefined and may mean the product's short market life.",
        consumer="Ask whose lifetime, what is covered and who honours it.",
        question="What does 'lifetime' mean here, what is excluded and who provides the service?",
        patterns=(r"\blife[\s\-]?time\s+(?:warranty|guarantee(?:d)?|validity|replacement)\b",),
    ),
    Rule(
        id="quality.money_back", dimension="quality", severity="verify", status="unverified", points=10,
        title="Money-back promise", tactic="Risk reversal",
        why="Refunds often depend on conditions such as unopened packs or short time limits.",
        consumer="Read the refund conditions before buying.",
        question="What are the exact conditions and time limit for the refund?",
        patterns=(
            r"(?:\b\d+[\s\-]?days?\s+)?\bmoney[\s\-]?back(?:\s+guarantee(?:d)?)?\b\*?",
            r"\bfull\s+refund\s+guarantee(?:d)?\b",
        ),
    ),
    Rule(
        id="quality.clinical_claim", dimension="quality", severity="medium", status="unverified", points=30,
        title="Scientific proof claimed but not shown", tactic="Borrowed authority",
        why="No study, lab or reference is named, so the claim cannot be checked.",
        consumer="'Proven' means little unless you can see the proof.",
        question="Which study or laboratory report proves this, and can I read it?",
        patterns=(
            r"\b(?:clinically|scientifically|medically|laboratory|lab|dermatologically|dermatologist)[\s\-]+(?:proven|tested|validated|approved)(?:\s+formula)?\b",
            r"\bproven\s+by\s+(?:science|research|studies)\b",
            r"\b(?:research|studies|science)\s+(?:shows?|proves?)\b",
        ),
    ),
    Rule(
        id="quality.certification", dimension="quality", severity="verify", status="unverified", points=15,
        title="Certification claim to check", tactic="Borrowed authority",
        why="This system cannot confirm certifications. Without a reference number you cannot easily check it either.",
        consumer="Look the certificate up on the issuing body's official website.",
        question="What is the certificate or licence number?",
        patterns=(
            r"\b(?:fda|(?-i:WHO)(?:[\s\-]?gmp)?|gmp|iso(?:[\s:\-]?\d{4,5}(?::\d{4})?)?|fssai|ayush|(?-i:BIS)|(?-i:ISI)|(?-i:CE)|usda|haccp|nsf|agmark)"
            r"[\s\-]*(?:approved|certified|certification|registered|marked?|accredited|licensed)\b",
            r"\b(?:government|govt\.?)[\s\-]+(?:of\s+india[\s\-]+)?(?:approved|certified|authori[sz]ed|recogni[sz]ed)\b",
            r"\bcertified\s+(?:organic|genuine|pure)\b",
            r"\baward[\s\-]?winning\b",
        ),
    ),
    Rule(
        id="quality.authority_endorsement", dimension="quality", severity="verify", status="unverified", points=18,
        title="Unnamed expert or celebrity endorsement", tactic="Borrowed authority",
        why="No person or organisation is named.",
        consumer="'Doctors recommend' means little if no doctor is identified.",
        question="Which doctors or experts recommend it, and were they paid?",
        patterns=(
            r"\b(?:doctor|dermatologist|dentist|expert|scientist|physician|nutritionist)(?:'s|s'|s)?[\s\-]+(?:recommended|approved|trusted|formulated)\b",
            r"\b(?:recommended|approved|trusted|formulated|endorsed|used)\s+by\s+(?:(?:leading|top|india'?s|many|over\s+\d+[\d,]*\+?)\s+){0,2}"
            r"(?:doctors?|dermatologists?|dentists?|experts?|scientists?|physicians?|celebrit(?:y|ies)|stars?)\b",
            r"\bas\s+seen\s+on\s+(?:tv|television)\b",
            r"\bcelebrity[\s\-]+(?:recommended|favou?rite|choice|approved)\b",
        ),
    ),
    Rule(
        id="quality.superlative", dimension="quality", severity="verify", status="unverified", points=10,
        title="Unproven 'best / No.1' claim", tactic="Puffery",
        why="No source or ranking is given.",
        consumer="Treat this as the seller's opinion.",
        question="Who ranked it number one, and when?",
        patterns=(
            r"(?:\b(?:india|world|asia)'?s\s+)?(?:#\s?1\b|\bno\.?\s?1\b|\bnumber\s+(?:one|1)\b)(?:\s+(?!with\b|for\b|in\b|on\b)[\w\-]+){0,2}",
            r"\b(?:india|world|asia|country)'?s\s+(?:best|most\s+(?:trusted|loved|powerful|effective|advanced|popular)|largest|finest|leading)\b"
            r"(?:\s+(?!with\b|for\b|in\b|on\b)[\w\-]+)?",
            r"\bbest\s+(?:[\w\-]+\s+){0,2}?in\s+(?:india|the\s+world|the\s+market|town|class)\b",
        ),
    ),
    Rule(
        id="quality.popularity", dimension="quality", severity="verify", status="unverified", points=10,
        title="Popularity figures you can't check", tactic="Social proof",
        why="Customer counts and star ratings quoted inside an ad cannot be checked from the ad.",
        consumer="Look for reviews on sites the seller does not control.",
        question="Where can I read independent reviews?",
        patterns=(
            r"\b(?:trusted|loved|used|chosen)\s+by\s+(?:over\s+|more\s+than\s+)?(?:\d[\d,.]{0,15}\s*\+?\s*(?:lakhs?|crores?|million|thousand|k\b|m\b)?\+?\s*)?"
            r"(?:happy\s+)?(?:customers?|people|users?|families|indians|millions)\b",
            r"\b(?:over\s+|more\s+than\s+)?\d[\d,.]{0,15}\s*\+?\s*(?:lakhs?|crores?|million|thousand|k\b)?\+?\s+(?:happy|satisfied)\s+(?:customers?|users?|clients?|families|buyers?)\b",
            r"\b\d[\d,.]{0,15}\s*(?:lakhs?|crores?|million)\+?\s+(?:units?\s+)?(?:sold|customers?|users?|downloads?)\b",
            r"[★⭐]{3,}",
            r"\brated\s+[45](?:\.\d)?\s*(?:/\s*5|stars?|[★⭐])(?:\s+by\s+\d[\d,]{0,15}\+?\s*(?:buyers?|customers?|users?|people))?",
            r"\b(?:best|top)[\s\-]?sell(?:ing|er)\b",
            r"\b[45](?:\.\d)?\s*(?:/\s*5\s*)?(?:[★⭐]|stars?[\s\-]+rat(?:ed|ing))",
        ),
    ),
    Rule(
        id="quality.testimonial", dimension="quality", severity="medium", status="unverified", points=30,
        title="Testimonial that can't be traced", tactic="Social proof",
        why="A quoted success story cannot be traced to a real, unpaid customer, and one story is not typical results.",
        consumer="One person's story is not proof it will work for you.",
        question="Is this a real, unpaid customer, and are these results typical?",
        patterns=(
            r"\"[^\"\n]{0,120}?\b(?:i|my|me)\b[^\"\n]{0,120}?\"(?:\s*[\-–—~]\s*(?-i:[A-Z])[\w.]*(?:\s+(?-i:[A-Z])[\w.]*)?)?",
            r"\bchanged\s+my\s+life\b",
        ),
    ),
    Rule(
        id="quality.results_vary", dimension="quality", severity="verify", status="unverified", points=10,
        title="'Results may vary' disclaimer", tactic="Fine print",
        why="The small print walks back the headline promise.",
        consumer="The seller is telling you the advertised result may not happen.",
        question="What result does a typical buyer get?",
        patterns=(r"(?:\*\s{0,2})?\b(?:individual\s+)?results\s+(?:may|can|might|will)\s+(?:vary|differ)\b",),
    ),
    Rule(
        id="quality.purity", dimension="quality", severity="verify", status="unverified", points=10,
        title="'100% genuine / natural' claim", tactic="Reassurance",
        why="An absolute purity or authenticity claim is not supported by anything in the ad.",
        consumer="'Natural' does not automatically mean safe, and 'genuine' should be backed by a bill and warranty.",
        question="How can I verify that it is genuine, and what exactly is in it?",
        patterns=(
            r"\b100\s?%\s*(?:genuine|original|authentic|natural|herbal|ayurvedic|organic|pure|chemical[\s\-]?free)"
            r"(?:\s+(?:and|&)\s+(?:genuine|original|authentic|natural|safe|pure))?\b",
        ),
    ),
]

RULES = URGENCY_RULES + PRICE_RULES + QUALITY_RULES  # marketplace rules are included in PRICE_RULES/QUALITY_RULES above

# --------------------------------------------------------------------------- #
# Transparency signals: (title, note, pattern). Shown in green, never scored.
# --------------------------------------------------------------------------- #
SIGNAL_PATTERNS = [
    ("Tax-inclusive price stated", "Confirm the same total at checkout.",
     r"\b(?:inclusive\s+of\s+(?:all\s+)?taxes|all\s+taxes\s+included|incl\.?\s+(?:of\s+)?(?:all\s+)?taxes|including\s+(?:gst|all\s+taxes))\b"),
    ("Delivery cost stated", "Free delivery is stated. Check it applies to your address and order.",
     r"\bfree\s+(?:home\s+)?(?:delivery|shipping)\b(?!\s?\*)"),
    ("Return window stated", "A return or replacement period is given. Read its conditions.",
     r"\b\d+[\s\-]?days?\s+(?:[\w\-]+\s+){0,2}?(?:returns?|replacement|refunds?|exchange)(?:\s+policy)?\b"),
    ("Warranty period stated", "A fixed warranty period is given. Ask for it on the invoice.",
     r"\b\d+[\s\-]?(?:year|yr|month)s?[\s\-]+(?:[\w']+\s+)?(?:warranty|guarantee)\b"),
    ("Offer dates stated", "The offer has a calendar date, which you can hold the seller to.",
     r"\b(?:from\s+)?\d{1,2}(?:st|nd|rd|th)?(?:\s+" + MONTHS + r")?\s*(?:to|till|until|-|–)\s*\d{1,2}(?:st|nd|rd|th)?\s+" + MONTHS
     + r"\b(?:\s+\d{4})?|\b(?:valid\s+)?(?:till|until)\s+\d{1,2}(?:st|nd|rd|th)?\s+" + MONTHS + r"\b(?:\s+\d{4})?"),
    ("Where to read the terms", "The ad points to the full terms. Read them.",
     r"\b(?:full\s+)?(?:terms|t&cs?|details)\s+(?:at|on)\s+(?:www\.)?[\w\-]+(?:\.[\w\-]+)+(?:/[\w./\-]*[\w/\-])?"),
    ("Reference number you can look up", "Check it on the issuer's official register. Not verified by AdShield.",
     r"\b(?:lic(?:ence|ense)?|reg(?:istration|n)?|cert(?:ificate)?|cm/l)\.?\s*(?:no\.?|number|#)?\s*[:#\-]?\s*(?=[A-Z0-9/\-]*\d{5})[A-Z0-9/\-]{6,}"),
    ("Checkable specification", "A concrete figure you can compare with the maker's data sheet.",
     r"\b\d+(?:\.\d+)?[\s\-]?(?:GB|TB|mAh|MP|GHz|Hz|inch(?:es)?|W|kW|litres?|GSM|MB/s|rpm)\b"),
    ("Claims no hidden charges", "Unverified until you see the final bill.",
     r"\bno\s+(?:hidden|extra|additional)\s+(?:charges?|costs?|fees?)\b"),
]
