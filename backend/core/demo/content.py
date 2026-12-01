"""Sample documents for the public demo (`manage.py seed_demo`).

Acme Support is the workspace used by `chat/eval/acme_questions.json`: the facts and page numbers
below are what the evaluation expects, so change them together. Keep off-topic facts out of these
texts (gift cards, store opening hours, company leadership): the evaluation checks that the
assistant declines such questions.
"""

ACME_HANDBOOK = [
    # Page 1
    "Acme Customer Handbook\n\n"
    "Returns and refunds\n\n"
    "Unused items can be returned within 30 days of delivery. Items must be in their original packaging "
    "with all accessories and the receipt or order number.\n\n"
    "To start a return, open the order in your Acme account, choose Return item and print the prepaid "
    "return label. Drop the parcel at any partner post office.\n\n"
    "Refunds are issued to the original payment method within 5 business days after the returned item "
    "arrives at our warehouse. Customers get an email when the refund is sent.\n\n"
    "Personalized products and opened software licences can't be returned.",
    # Page 2
    "Shipping\n\n"
    "Standard delivery takes 3 to 5 business days. Shipping is free for orders over 50 dollars; smaller "
    "orders pay a flat fee of 4.99 dollars.\n\n"
    "Express delivery costs 12 dollars and arrives on the next business day when the order is placed "
    "before 2 pm.\n\n"
    "Every order gets a tracking link by email as soon as it leaves the warehouse. We currently deliver "
    "to the United States and Canada.\n\n"
    "If a parcel shows as delivered but didn't arrive, the customer should contact support within "
    "7 days so we can open an investigation with the carrier.",
    # Page 3
    "Warranty\n\n"
    "All electronics have a 2 year warranty that covers manufacturing defects, counted from the "
    "delivery date.\n\n"
    "Accidental damage and water damage are not covered: for example a cracked screen after a drop, or "
    "a phone or headphones that got wet. Batteries that lost capacity through normal use are not "
    "covered either.\n\n"
    "To make a warranty claim, the customer sends the serial number, a short description of the "
    "problem and a photo or video. Approved claims are repaired or replaced within 10 business days, "
    "and Acme pays for shipping in both directions.",
]

RETURNS_POLICY = (
    "Return policy\n\n"
    "Items can be returned within 30 days of delivery.\n"
    "Refunds are issued to the original payment method within 5 business days.\n\n"
    "Exchanges: a customer can swap an item for a different size or colour within the same 30 days. "
    "The new item ships for free.\n\n"
    "Damaged on arrival: if an item arrives broken, the customer reports it within 48 hours with a "
    "photo of the item and the box. We send a free replacement and a return label for the damaged one."
)

SUPPORT_PLAYBOOK = [
    # Page 1
    "Support team playbook\n\n"
    "Response targets\n\n"
    "Every new ticket gets a first reply within one business day. Urgent tickets get a first reply "
    "within 4 hours. A ticket is urgent when the customer was charged twice, an order is lost, or a "
    "product is unsafe to use.\n\n"
    "Always link the policy page you used, so the customer can read the exact rule. If the documents "
    "don't answer the question, say so and escalate instead of guessing.",
    # Page 2
    "Escalation and approvals\n\n"
    "Refunds over 500 dollars must be approved by a team lead before they are issued.\n\n"
    "Suspected fraud, chargebacks and payment errors go to the payments team through the Payments "
    "queue; never ask the customer for full card numbers.\n\n"
    "Tone: be brief and specific, use the customer's name, and give a date when something will happen "
    "instead of \"soon\".",
]

EMPLOYEE_HANDBOOK = [
    # Page 1
    "Employee handbook\n\n"
    "Your first week\n\n"
    "On the first day your team lead walks you through the product and introduces you to a buddy, a "
    "colleague who answers everyday questions during your first month.\n\n"
    "By the end of the first week you should have access to email, the ticket system and the internal "
    "wiki, and you will have shadowed at least three support conversations.",
    # Page 2
    "Time off\n\n"
    "Full-time employees get 20 days of paid leave per year, plus public holidays.\n\n"
    "Request leave in the HR portal at least two weeks in advance; your team lead approves it. Sick "
    "leave doesn't need advance notice, but tell your team lead before the start of your shift.\n\n"
    "Up to 5 unused leave days can be carried over to the next year.",
    # Page 3
    "Equipment and security\n\n"
    "Every employee receives a laptop and a headset. Lost or stolen equipment must be reported to IT "
    "within 24 hours.\n\n"
    "Use the company password manager for every work account and turn on two-factor authentication. "
    "Never share customer data outside the ticket system.",
]

WORKSPACES = [
    {
        "name": "Acme Support",
        "description": "Customer support knowledge: returns, shipping, warranty and the team playbook.",
        "documents": [
            {"title": "Acme-Handbook.pdf", "pages": ACME_HANDBOOK},
            {"title": "Returns-policy.txt", "text": RETURNS_POLICY},
            {"title": "Support-playbook.pdf", "pages": SUPPORT_PLAYBOOK},
        ],
    },
    {
        "name": "People & Onboarding",
        "description": "Guides for new employees: first week, time off and equipment.",
        "documents": [
            {"title": "Employee-handbook.pdf", "pages": EMPLOYEE_HANDBOOK},
        ],
    },
]
