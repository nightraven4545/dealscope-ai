"""Reviewed face-statement locations and the v1 metric dictionary, in display order."""

VERSION = "annual-usd-v1"
YEARS = (2023, 2024, 2025)
TAGS = {
    "revenue": (
        "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet",
        "Revenues",
    ),
    "gross_profit": ("GrossProfit",),
    "operating_income": ("OperatingIncomeLoss",),
    "net_income": ("NetIncomeLoss",),
    "operating_cash_flow": ("NetCashProvidedByUsedInOperatingActivities",),
    "capex": ("PaymentsToAcquirePropertyPlantAndEquipment",),
    "accounts_receivable": ("AccountsReceivableNetCurrent",),
    "inventory": ("InventoryNet",),
}
INSTANTS = {"accounts_receivable", "inventory"}
# Printed row labels gate which iXBRL facts can serve as consolidated statement evidence.
ROWS = {
    "income": {
        "revenue": r"(?:net sales|net revenues?|revenues?)",
        "gross_profit": r"gross profit",
        "operating_income": r"(?:operating income|operating earnings|income from operations)",
        "net_income": r"net (?:income|earnings)(?: attributable to (?:msc industrial|w\.w\. grainger, inc\.))?",
    },
    "balance": {
        "accounts_receivable": r"(?:trade )?accounts receivable(?:[ ,—–-]+net.*| \(less allowance.*\))",
        "inventory": r"inventor(?:ies|y)(?:\s*[–—,-]\s*net)?",
    },
    "cash": {
        "operating_cash_flow": r"(?:net )?cash (?:provided by|used in) operating activities",
        "capex": r"(?:capital expenditures|purchases of property and equipment|expenditures for property, plant and equipment)",
    },
}
# Zero-based XHTML tables (income, balance sheet, cash flows), reviewed in each exact revision.
TABLES = {
    "d71b32b43c3b7568d041fea732f593028829c625c101d8495f21e20e0dac1d0d": (23, 25, 26),
    "e9b0bccd50eccffaa7b3f514a29d2c3078a9f1c9ff1ef136f527ae4efc4c46e7": (8, 10, 11),
    "a209c161d6dc2b7c506a60c5b0b823a7a1044e09f0fcfe6bdb7e9df3d237c212": (22, 24, 25),
    "40b1ce8124f4c7ac0946f1ce4618c1bab5c8742021a1a307a36597339141d351": (76, 75, 79),
    "a7d4f6c9bd380b8fab63fc4cb1e9b5ab20b5ff5b1fb2c07958a87ba2847a9fd0": (49, 48, 52),
    "181472f192205c2b412e362ef6c78e0157095422c4acbf45d3fdb6e00bf231cf": (19, 21, 22),
    "5720ff4b81a3fb4f244e6f92d5c462658652afc5af030b6356c7efa10abffcda": (19, 21, 22),
    "708c9046aac84bd1a58fa2c1b4800f2484f062706774b739fbe0c0a1b0cc0db6": (23, 22, 26),
    "23169727227710432b8c86460b6b4ccc146148f43fb4a260319e1be23ea37d05": (22, 21, 25),
}


class FinanceError(ValueError):
    """Safe operational failure code for an offline reconciliation."""
