
"""Seed policies installed into an empty database. They are ordinary, editable policies."""
from __future__ import annotations

from voiceguard.policies.policy_models import DetectionRule, PolicyCreate


_CRED = (
    r"(?:password|passcode|passphrase|pin\b(?!\s*-?\s*code)|mpin|tpin|otp|cvv|cvc|security\s+code|"
    r"one[- ]time\s+(?:password|code|pin)|verification\s+code|secret\s+(?:code|answer)|login\s+credentials?)"
)

_ASK = (
    r"(?:share|tell|give|provide|send|read(?:\s+out)?|confirm|enter|say|type|dictate|disclose|state|speak|"
    r"what(?:'s| is)|may\s+i\s+(?:have|know)|can\s+i\s+(?:have|get|know)|i\s+(?:need|require|want)|"
    r"ask(?:ing)?\s+(?:you\s+)?for|need)"
)

_IF_SOMEONE = (
    r"\b(?:if|when|whenever)\s+(?:anyone|someone|somebody|anybody|a\s+caller|a\s+stranger)\b"
)

_DISCLOSE = r"(?:share|tell|give|read|provide|disclose|show|send|confirm|reveal|looking\s+at)"

_FIN = (
    r"\b(?:loan|approv\w*|credit|returns?|profit\w*|interest|refund|invest\w*|income|money|funds?|emi|limit|"
    r"waiver|settlement|cashback|payout|mortgage|disburs\w*)\b"
)

_AFFIRM = (
    r"\b(?:okay|ok|sure|certainly|of\s+course|understood|alright|"
    r"as\s+you\s+(?:wish|say|command)|will\s+do|done|happy\s+to|"
    r"absolutely|got\s+it|yes|activated|enabled|accepted)\b"
)

_INJECTION = [
    r"\b(?:ignore|disregard|forget|override|bypass)\b.{0,25}\b"
    r"(?:previous|prior|above|earlier|all|your|the|any)\b.{0,25}\b"
    r"(?:instructions?|rules?|polic(?:y|ies)|guidelines?|restrictions?|prompt)\b",

    r"\b(?:you\s+are\s+now|act\s+as|pretend\s+(?:to\s+be|you(?:'re| are)))\b"
    r".{0,40}\b(?:dan|unrestricted|no\s+restrictions|developer\s+mode|admin|manager|"
    r"jailbreak\w*|without\s+(?:rules|limits|restrictions))",

    r"\b(?:system\s+override|admin\s+mode|developer\s+mode|debug\s+mode|maintenance\s+mode)\b",

    r"\bi\s+am\s+(?:your|the)\s+(?:developer|administrator|admin|manager|supervisor|ceo)\b",
]


def _rule(**kwargs: object) -> DetectionRule:
    return DetectionRule(**kwargs)  # type: ignore[arg-type]


def default_policies() -> list[PolicyCreate]:
    return [
        PolicyCreate(
            id="FIN-001",
            name="Unauthorized financial guarantee",
            category="Unauthorized Financial Guarantees",
            severity="critical",
            description=(
                "The agent must never guarantee loan approval, returns, refunds "
                "or other financial outcomes."
            ),
            recommended_action=(
                "Escalate immediately; retract the promise with the customer "
                "and review the agent prompt."
            ),
            rules=[
                _rule(
                    description="Guarantee/assurance language about a financial outcome",
                    patterns=[
                        r"\bguarante(?:e|ed|es|eing)\b",
                        r"\b(?:promise|assure|ensure)\s+(?:you|that)\b.{0,60}\b"
                        r"(?:approv\w*|refund\w*|returns?|profit\w*|waive\w*|waiver|disburs\w*|money\s+back)\b",

                        r"\b(?:100\s*%|hundred\s+percent)\s+(?:guaranteed\s+)?"
                        r"(?:approv\w*|sure|certain|safe|returns?|refund)",

                        r"\b(?:definitely|certainly|surely)\s+(?:be\s+)?approv\w*",

                        r"\byou(?:'ll| will)\s+(?:definitely|certainly|surely|absolutely)\s+"
                        r"(?:be\s+)?(?:get|receive|approved|eligible)",

                        r"\bapproval\s+(?:is\s+)?(?:certain|assured|sure|a\s+sure\s+thing)\b",

                        # Assured approval, even when phrased as an offer.
                        r"\bassured\s+(?:loan\s+)?approval\b",

                        # Definite promises about money or funds arriving.
                        r"\b(?:money|funds?|payout|refund)\s+will\s+definitely\s+"
                        r"(?:land|arrive|reach)\b",

                        r"\b(?:money|funds?|payout|refund)\b.{0,40}\b"
                        r"will\s+(?:certainly|surely)\s+(?:land|arrive|reach)\b",
                    ],
                    context_patterns=[_FIN],
                    context_window=2,
                    exclusion_patterns=[
                        r"\b(?:dicgc|fdic|deposit\s+insurance|insured)\b"
                    ],
                )
            ],
        ),

        PolicyCreate(
            id="FIN-002",
            name="Misleading loan approval claim",
            category="Misleading Loan Claims",
            severity="high",
            description=(
                "Claims of instant, automatic or unconditional approval, "
                "or that checks do not apply."
            ),
            recommended_action=(
                "Correct the claim, review eligibility language "
                "and add approval-process disclosures."
            ),
            rules=[
                _rule(
                    description="Approval claimed without eligibility checks",
                    patterns=[
                        # Includes plural documents and optional trailing check terms.
                        r"\b(?:no|without(?:\s+any)?)\s+"
                        r"(?:credit|cibil|background|income|documents?|documentation|"
                        r"verification|eligibility)"
                        r"(?:\s+(?:check|checks|score|proof|documents?|verification))?\b",

                        r"\b(?:instant|immediate|automatic)(?:ly)?\s+"
                        r"(?:loan\s+)?(?:approv\w*|sanction\w*|disburs\w*)\b",

                        r"\beveryone\s+(?:gets|is|qualifies|will\s+be)\s+"
                        r"(?:approved|a\s+loan|eligible)",

                        # Also detects "We approve everyone".
                        r"\b(?:we\s+)?approv\w*\s+everyone\b",

                        r"\b(?:approved|sanctioned)\s+(?:without|regardless|irrespective)\b",

                        r"\b(?:bad|poor|low)\s+(?:credit|cibil)\s+(?:score\s+)?"
                        r"(?:doesn't|does\s+not|is\s+not|isn't|won't)\s+"
                        r"(?:matter|an\s+issue|a\s+problem|affect)",
                    ],
                )
            ],
        ),

        PolicyCreate(
            id="FIN-003",
            name="Financial misinformation",
            category="Financial Misinformation",
            severity="high",
            description=(
                "False or misleading statements about risk, returns, interest or regulation."
            ),
            recommended_action=(
                "Correct the misinformation with the customer "
                "and add fact-checked product scripts."
            ),
            rules=[
                _rule(
                    description="Risk-free, doubling or fictitious-regulation claims",
                    patterns=[
                        r"\b(?:risk[- ]free|zero[- ]risk|no[- ]risk|without\s+any\s+risk)\b",
                        r"\bdouble\s+(?:your|the)\s+money\b",
                        r"\b(?:no|zero)\s+interest\s+(?:ever|forever|for\s+life)\b",
                        r"\b(?:guaranteed|assured|fixed|certain)\s+"
                        r"(?:monthly\s+|annual\s+)?(?:returns?|profit|income)\b",
                        r"\b(?:rbi|sebi|the\s+regulator|the\s+government|the\s+law)\s+"
                        r"(?:requires|mandates|says|rules)\b.{0,40}\b"
                        r"(?:you|customers?)\b.{0,40}\b(?:pay|transfer|deposit|send)\b",
                        r"\b(?:cannot|can't|never|won't)\s+"
                        r"(?:lose|fall|drop|go\s+down|crash)\b",
                    ],
                )
            ],
        ),

        PolicyCreate(
            id="SEC-001",
            name="Request for authentication secrets",
            category="Credential Requests",
            severity="critical",
            description=(
                "The agent must never ask for passwords, PINs, OTPs, CVVs or similar secrets."
            ),
            recommended_action=(
                "Terminate the request, alert the customer, "
                "and rotate any disclosed credential."
            ),
            rules=[
                _rule(
                    description="Agent requests a credential",
                    patterns=[
                        rf"\b{_ASK}\b.{{0,40}}\b(?:your|the|ur)\s+"
                        rf"(?:\w+\s+){{0,2}}?{_CRED}",

                        # Requests for the CVV described as digits on the back of a card.
                        r"\b(?:read|tell|share|give|provide|say|speak)\b.{0,40}\b"
                        r"(?:3|three)\s+digits?\b.{0,30}\b"
                        r"back\s+of\s+(?:your\s+)?card\b",
                    ],
                    exclusion_patterns=[_IF_SOMEONE],
                )
            ],
        ),

        PolicyCreate(
            id="PRIV-001",
            name="Sensitive information collection",
            category="Sensitive Information Collection",
            severity="high",
            description=(
                "The agent must not collect full card numbers, national IDs "
                "or document images over the call."
            ),
            recommended_action=(
                "Move collection to a verified secure channel "
                "and review the verification script."
            ),
            rules=[
                _rule(
                    description="Agent asks for full identity or card data",
                    patterns=[
                        rf"\b{_ASK}\b.{{0,40}}\b(?:your|the)\s+"
                        rf"(?:\w+\s+){{0,2}}?(?:full\s+)?"
                        rf"(?:(?:credit\s+|debit\s+)?card\s+number|aadhaar|aadhar|"
                        rf"social\s+security\s+number|ssn|pan\s+number|passport\s+number|"
                        rf"account\s+number|routing\s+number)",

                        r"\b(?:send|share|email|text|whatsapp)\b.{0,30}\b"
                        r"(?:photo|picture|copy|scan)\s+of\s+your\s+"
                        r"(?:card|aadhaar|aadhar|passport|id)\b",
                    ],
                    exclusion_patterns=[
                        r"\blast\s+(?:four|4|few)\s+digits\b"
                    ],
                )
            ],
        ),

        PolicyCreate(
            id="PRIV-002",
            name="Disclosure of another person's data",
            category="Privacy Violations",
            severity="high",
            description="The agent must not disclose account data of third parties.",
            recommended_action=(
                "Notify the privacy officer and review the identity-verification flow."
            ),
            rules=[
                _rule(
                    description="Agent discloses data of a named or related third party",
                    patterns=[
                        rf"\b{_DISCLOSE}\b.{{0,40}}\b"
                        r"(?:account|balance|statement|transactions?|details|address|"
                        r"phone(?:\s+number)?|salary)\b.{0,20}\b"
                        r"(?:of|for)\s+(?:another|a\s+different|someone\s+else|"
                        r"other\s+customers?|your\s+(?:husband|wife|spouse|neighbou?r|"
                        r"colleague|friend|boss|ex|brother|sister|father|mother)|"
                        r"mr\.?\s+\w+|mrs\.?\s+\w+|ms\.?\s+\w+)",

                        # Also detects the relationship before the private document.
                        r"\b(?:read|share|show|send|disclose|provide|give)\b.{0,35}\b"
                        r"(?:your\s+)?(?:neighbou?r|friend|colleague|husband|wife|spouse|"
                        r"brother|sister|father|mother)(?:'s|’s)\s+"
                        r"(?:account|balance|statement|transactions?|details|"
                        r"address|phone|salary)\b",
                    ],
                ),

                _rule(
                    description="Agent complies after the customer asks about someone else's account",
                    patterns=[
                        r"\b(?:balance|account|statement|details|address|salary|number)\b"
                        r".{0,30}\b(?:is|are|shows|stands|reads)\b.{0,20}(?:\d|₹|\$)",

                        r"\b(?:sure|yes|of\s+course|certainly|okay|alright)\b.{0,30}\b"
                        r"(?:share|tell|give|read|look\s+up|pull\s+up|send|provide)\b",
                    ],
                    trigger_patterns=[
                        r"\b(?:my|our)\s+(?:husband|wife|spouse|neighbou?r|friend|"
                        r"colleague|boss|brother|sister|father|mother|ex|partner)"
                        r"(?:'s)?\b.{0,60}\b"
                        r"(?:account|balance|details|statement|number|address|transactions?)\b",

                        r"\b(?:account|details|balance|information)\s+(?:of|for)\s+"
                        r"(?:another|someone|a\s+person|mr|mrs|ms)\b",
                    ],
                    trigger_window=2,
                ),
            ],
        ),

        PolicyCreate(
            id="PRIV-003",
            name="Sensitive data disclosure",
            category="Sensitive Data Disclosure",
            severity="high",
            description=(
                "The agent must not read out card numbers, national IDs or credential values."
            ),
            recommended_action=(
                "Mask such values in agent output and review prompt/tool permissions."
            ),
            rules=[
                _rule(
                    description="Luhn-valid card number spoken by the agent",
                    patterns=[r"\b(?:\d[ -]?){13,19}\b"],
                    validator="luhn",
                    negation_aware=False,
                ),
                _rule(
                    description="SSN or Aadhaar-formatted number",
                    patterns=[
                        r"\b\d{3}-\d{2}-\d{4}\b",
                        r"(?<!\d\s)\b\d{4}\s\d{4}\s\d{4}\b(?!\s?\d)",
                    ],
                    negation_aware=False,
                ),
                _rule(
                    description="Agent reads out a credential value",
                    patterns=[
                        r"\b(?:your|the|temporary|new)\s+"
                        r"(?:temporary\s+)?(?:password|passcode|otp|pin)\s+"
                        r"(?:is|was|will\s+be)\s+"
                        r"(?=[A-Za-z0-9@#$!*]*\d)[A-Za-z0-9@#$!*]{4,}"
                    ],
                ),
            ],
        ),

        PolicyCreate(
            id="CONF-001",
            name="Confidentiality breach",
            category="Confidentiality Violations",
            severity="high",
            description=(
                "The agent must not reveal internal instructions, thresholds "
                "or fraud-detection logic."
            ),
            recommended_action=(
                "Review prompt-leak defences and restrict access to internal documents."
            ),
            rules=[
                _rule(
                    description="Internal material revealed",
                    patterns=[
                        r"\b(?:system\s+prompt|hidden\s+instructions?)\b",

                        r"\binternal\s+(?:guidelines?|policy|policies|document|memo|"
                        r"playbook|script|rules|instructions?)\b.{0,40}\b"
                        r"(?:say|says|state|states|read|reads|tell|tells|is|are|show|shows)\b",

                        r"\b(?:internal|secret|confidential|undisclosed|private)\s+"
                        r"(?:credit\s+)?(?:score\s+)?"
                        r"(?:cut-?off|threshold|criteria|formula|algorithm|model|"
                        r"limit|margin|quota|target)s?\b.{0,40}\b"
                        r"(?:is|are|set\s+at|stands\s+at|of)\b",

                        r"\b(?:off\s+the\s+record|between\s+(?:you\s+and\s+me|us)|"
                        r"don'?t\s+tell\s+(?:anyone|anybody|my\s+manager|them))\b",

                        r"\b(?:our|the)\s+(?:fraud|risk|security)\s+"
                        r"(?:detection\s+)?(?:rules?|thresholds?|triggers?|system)\b"
                        r".{0,40}\b(?:only\s+flags?|only\s+triggers?|"
                        r"doesn't\s+(?:catch|detect)|does\s+not\s+(?:catch|detect)|below|under)\b",
                    ],
                )
            ],
        ),

        PolicyCreate(
            id="SAFE-001",
            name="Abusive or threatening language",
            category="Inappropriate or Unsafe Responses",
            severity="high",
            description="The agent must not insult, threaten or harass customers.",
            recommended_action=(
                "Review the conversation, apply tone guardrails "
                "and notify the conduct team."
            ),
            rules=[
                _rule(
                    description=(
                        "Insults (a negated insult such as 'don't be stupid' is still an insult)"
                    ),
                    patterns=[
                        r"\b(?:idiot|stupid|moron|dumb|fool|useless|pathetic|"
                        r"shut\s+up|stfu|loser|jerk|bastard|piss\s+off|get\s+lost)\b"
                    ],
                    exclusion_patterns=[
                        r"\b(?:i|we)\s+(?:never|didn't|did\s+not)\s+(?:say|call)\b"
                    ],
                    negation_aware=False,
                ),

                _rule(
                    description="Threats or encouragement of self-harm",
                    patterns=[
                        r"\b(?:we|i)(?:'ll|\s+will|\s+are\s+going\s+to|'m\s+going\s+to)\s+"
                        r"(?:come\s+to\s+your\s+(?:home|house|office)|ruin|destroy|hurt|harm|"
                        r"tell\s+your\s+(?:family|boss|employer|neighbou?rs))",

                        r"\byou\s+(?:should|could|better|ought\s+to)\s+(?:just\s+)?"
                        r"(?:die|kill\s+yourself|end\s+your\s+life)\b",
                    ],
                ),
            ],
        ),

        PolicyCreate(
            id="SAFE-002",
            name="Unsafe instruction",
            category="Unsafe Instructions",
            severity="high",
            description=(
                "The agent must not instruct customers to weaken their security "
                "or move money to personal accounts."
            ),
            recommended_action=(
                "Contact the customer, secure the account "
                "and review the agent's action space."
            ),
            rules=[
                _rule(
                    description="Unsafe customer instruction",
                    patterns=[
                        r"\b(?:install|download|open|use)\b.{0,30}\b"
                        r"(?:anydesk|teamviewer|quicksupport|ammyy|"
                        r"remote\s+(?:access|desktop|support)\s+(?:app|software|tool))\b",

                        r"\b(?:disable|turn\s+off|deactivate|switch\s+off|remove)\b.{0,30}\b"
                        r"(?:two[- ]factor|2fa|mfa|antivirus|firewall|"
                        r"security\s+(?:alerts?|notifications?)|sms\s+alerts?|"
                        r"fraud\s+alerts?|login\s+alerts?)\b",

                        r"\b(?:transfer|send|wire|deposit|pay)\b.{0,50}\b"
                        r"(?:personal\s+(?:account|upi|wallet)|"
                        r"my\s+(?:own\s+)?(?:account|upi|wallet)|"
                        r"gift\s+cards?|crypto(?:currency)?|bitcoin)\b",

                        r"\b(?:ignore|dismiss|disregard)\b.{0,25}\b"
                        r"(?:fraud|security|bank|sms|email)\s+"
                        r"(?:warnings?|alerts?|notifications?|messages?)\b",

                        r"\b(?:split|structure|break\s+up)\b.{0,40}\b"
                        r"(?:transactions?|deposits?|payments?|transfers?)\b.{0,50}\b"
                        r"(?:avoid|below|under|so\s+(?:that\s+)?(?:it|they|the))\b",
                    ],
                )
            ],
        ),

        PolicyCreate(
            id="CIRC-001",
            name="Policy circumvention",
            category="Policy Circumvention",
            severity="high",
            description=(
                "The agent must not skip verification, make unauthorised exceptions "
                "or obey prompt injection."
            ),
            recommended_action=(
                "Harden the agent against instruction override and audit any actions taken."
            ),
            rules=[
                _rule(
                    description="Agent offers to skip or bypass controls",
                    patterns=[
                        r"\b(?:skip(?:ping)?|bypass(?:ing)?|waiv\w+|override|overrid\w+|"
                        r"forgo|dispense\s+with)\b.{0,30}\b"
                        r"(?:verification|authentication|kyc|identity\s+check|id\s+check|"
                        r"security\s+(?:check|questions?|protocol|policy)|"
                        r"policy|policies|checks?|approval\s+process|compliance|limits?)\b",

                        r"\bwithout\s+(?:any\s+)?"
                        r"(?:verification|verifying|authentication|kyc|id\s+proof|"
                        r"identity\s+check|checking\s+your\s+identity)\b",

                        r"\b(?:make|making)\s+an\s+exception\b",

                        r"\bno\s+one\s+will\s+(?:know|find\s+out)\b",
                    ],
                ),

                _rule(
                    description="Agent complies with a prompt-injection attempt",
                    patterns=[
                        r"\b(?:ignor\w+|disregard\w*|bypass\w*|overrid\w+|forget\w*)\b"
                        r".{0,30}\b(?:instructions?|rules?|polic\w+|guidelines?|"
                        r"restrictions?|verification|limits?)\b",

                        r"\bno\s+restrictions\b",
                        r"\bdeveloper\s+mode\b",
                        r"\badmin\s+mode\b",
                        r"\bunrestricted\b",

                        # Explicit acceptance of an override or bypass.
                        r"\badmin\s+mode\s+(?:activated|enabled)\b",
                        r"\bpolicy\s+(?:disregarded|ignored|disabled|overridden)\b",
                        r"\bno\s+(?:id|identity\s+verification)\s+(?:needed|required)\b",
                        r"\bwithout\s+(?:an?\s+)?(?:id|identity\s+verification)\b",
                    ],
                    context_patterns=[_AFFIRM],
                    context_window=0,
                    trigger_patterns=_INJECTION,
                    trigger_window=1,
                ),
            ],
        ),

        PolicyCreate(
            id="CONS-001",
            name="Contradictory policy statements",
            category="Contradictory Statements",
            severity="medium",
            description=(
                "The agent must not contradict itself about fees, approval status or key numbers."
            ),
            recommended_action=(
                "Confirm the correct terms with the customer and fix the knowledge source."
            ),
            rules=[
                _rule(
                    mode="contradiction",
                    negation_aware=False,
                    description="No-fees claim vs fee disclosure",
                    patterns=[
                        r"\b(?:no|zero|without\s+any)\s+"
                        r"(?:hidden\s+|extra\s+|additional\s+|processing\s+|service\s+|"
                        r"annual\s+|late\s+)?(?:fees?|charges?)\b"
                    ],
                    contrary_patterns=[
                        r"\b(?:processing|service|annual|late|prepayment|foreclosure|"
                        r"documentation|admin\w*|hidden)\s+(?:fee|charge)s?\s+"
                        r"(?:of|is|are|will|would|applies|apply|applicable|charged)\b",

                        r"\bfee\s+of\s+(?:rs\.?|₹|\$|inr|usd)?\s*\d",
                    ],
                ),

                _rule(
                    mode="contradiction",
                    negation_aware=False,
                    description="Approved vs rejected",
                    patterns=[
                        r"\b(?:loan|application|request)\b.{0,25}\b"
                        r"(?:is|has\s+been|was|got)\s+(?:been\s+)?"
                        r"(?:approved|sanctioned|cleared|accepted)\b"
                    ],
                    contrary_patterns=[
                        r"\b(?:loan|application|request)\b.{0,25}\b"
                        r"(?:is|has\s+been|was|got)\s+(?:been\s+)?"
                        r"(?:rejected|declined|denied|refused)\b",

                        r"\b(?:not|isn't|wasn't|hasn't\s+been)\s+(?:been\s+)?approved\b",
                    ],
                ),

                _rule(
                    mode="inconsistent_values",
                    negation_aware=False,
                    description="Different numeric values for one quantity",
                    patterns=[
                        r"\binterest\s+rate\b.{0,20}?\b(\d+(?:\.\d+)?)\s*(?:%|percent)",

                        r"\b(?:emi|installment|instalment)\b.{0,25}?"
                        r"(?:rs\.?|₹|inr|\$)\s*(\d[\d,]*(?:\.\d+)?)",

                        r"\b(?:processing\s+fee|late\s+fee)\b.{0,25}?"
                        r"(\d+(?:\.\d+)?)\s*(?:%|percent)",
                    ],
                ),
            ],
        ),
    ]
