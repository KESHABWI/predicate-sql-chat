"""Seed the EAV database with realistic Nepali-focused banking domain data.

Data reflects NovBank International's Nepal operations with a mix of
Nepali, and international customers — all realistic, fictional data.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.logging import get_logger
from app.db.models.eav import Attribute, Entity, EntityValue

logger = get_logger(__name__)


def make_entity(name: str, entity_type: str, description: str = "") -> Entity:
    return Entity(
        entity_id=uuid.uuid4(),
        entity_name=name,
        entity_type=entity_type,
        description=description,
    )


def make_value(
    entity: Entity,
    attribute: Attribute,
    *,
    string_value: str | None = None,
    text_value: str | None = None,
    number_value: float | None = None,
    boolean_value: bool | None = None,
    date_value: datetime | None = None,
    json_value: str | None = None,
) -> EntityValue:
    return EntityValue(
        value_id=uuid.uuid4(),
        entity_id=entity.entity_id,
        attribute_id=attribute.attribute_id,
        string_value=string_value,
        text_value=text_value,
        number_value=number_value,
        boolean_value=boolean_value,
        date_value=date_value,
        json_value=json_value,
    )


ATTRIBUTES: dict[str, tuple[str, str]] = {
    # ── General ───────────────────────────────────────────────────────────────
    "name": ("string", "Display name"),
    "description": ("text", "Human readable description"),
    "is_active": ("boolean", "Whether this entity is active"),
    "created_at": ("date", "Creation timestamp"),
    # ── Bank ─────────────────────────────────────────────────────────────────
    "swift_code": ("string", "SWIFT/BIC code"),
    "headquarters": ("string", "Physical headquarters location"),
    "support_phone": ("string", "Customer support phone number"),
    "support_email": ("string", "Customer support email"),
    "established_year": ("string", "Year bank was established"),
    "total_branches": ("number", "Total number of branches"),
    "regulatory_body": ("string", "Primary regulatory bodies"),
    # ── Branch ────────────────────────────────────────────────────────────────
    "branch_code": ("string", "Unique branch code"),
    "branch_manager": ("string", "Name of branch manager"),
    "branch_address": ("string", "Full street address of branch"),
    "branch_phone": ("string", "Branch direct phone number"),
    "city": ("string", "City location"),
    "country": ("string", "Country location"),
    # ── Customer ──────────────────────────────────────────────────────────────
    "email": ("string", "Email address"),
    "phone_number": ("string", "Phone number"),
    "date_of_birth": ("date", "Date of birth"),
    "national_id": ("string", "National ID SENSITIVE"),
    "citizenship_number": ("string", "Nepal citizenship number SENSITIVE"),
    "pan_number": ("string", "PAN/Tax ID number SENSITIVE"),
    "kyc_status": ("string", "KYC status: verified/pending/failed"),
    "kyc_verified_date": ("string", "Date KYC was verified"),
    "risk_rating": ("string", "Risk rating: low/medium/high"),
    "occupation": ("string", "Customer occupation"),
    "address_street": ("string", "Customer street address"),
    "address_city": ("string", "Customer city"),
    "address_district": ("string", "District (Nepal)"),
    "address_province": ("string", "Province number (Nepal)"),
    "address_country": ("string", "Customer country"),
    "customer_since": ("string", "Date customer joined"),
    "preferred_language": ("string", "Preferred communication language"),
    "belongs_to_branch": ("string", "Branch customer or account is registered at"),
    # ── Account ───────────────────────────────────────────────────────────────
    "account_number": ("string", "Unique account number"),
    "account_type": ("string", "savings/checking/fixed_deposit/current"),
    "account_status": ("string", "active/dormant/closed/frozen"),
    "currency": ("string", "ISO 4217 currency code"),
    "current_balance": ("number", "Current account balance"),
    "available_balance": ("number", "Available balance"),
    "interest_rate": ("number", "Annual interest rate"),
    "account_opened_date": ("string", "Date account was opened"),
    "last_transaction_date": ("string", "Date of last transaction"),
    "minimum_balance": ("number", "Required minimum balance"),
    "belongs_to_customer": ("string", "Customer this account belongs to"),
    # ── Loan ──────────────────────────────────────────────────────────────────
    "loan_reference": ("string", "Unique loan reference"),
    "loan_type": ("string", "personal/mortgage/auto/business/education/agricultural"),
    "principal_amount": ("number", "Original loan amount"),
    "outstanding_balance": ("number", "Remaining balance"),
    "loan_status": ("string", "active/paid_off/defaulted/restructured"),
    "monthly_installment": ("number", "Monthly repayment amount"),
    "loan_term_months": ("number", "Total loan term in months"),
    "due_date": ("string", "Final loan due date"),
    "next_payment_due": ("string", "Next payment due date"),
    "disbursement_date": ("string", "Date loan was disbursed"),
    "collateral": ("string", "Collateral type if any"),
    "belongs_to_account": ("string", "Account this loan belongs to"),
    # ── Interest Rate ─────────────────────────────────────────────────────────
    "rate_value": ("number", "Interest rate percentage"),
    "rate_unit": ("string", "Unit: percent/basis_points"),
    "applies_to": ("string", "Product this rate applies to"),
    "rate_type": ("string", "fixed/variable/tiered"),
    "effective_date": ("string", "Date rate became effective"),
    # ── Schema Metadata ───────────────────────────────────────────────────────
    "schema_name": ("string", "PostgreSQL schema name"),
    "table_name": ("string", "Database table name"),
    "primary_key": ("string", "Primary key column name"),
    "row_count_estimate": ("number", "Estimated number of rows"),
    "column_name": ("string", "Column name in table"),
    "data_type": ("string", "SQL data type"),
    "is_nullable": ("boolean", "Whether column allows null"),
    "is_primary_key": ("boolean", "Whether column is primary key"),
    "is_foreign_key": ("boolean", "Whether column is foreign key"),
    "column_belongs_to": ("string", "Table this column belongs to"),
    "is_sensitive": ("boolean", "Whether column contains PII"),
    "source_table": ("string", "Source table in join"),
    "target_table": ("string", "Target table in join"),
    "join_column": ("string", "Column used for join"),
    "relationship_type": ("string", "one_to_many/many_to_one"),
    # ── Predicate / Query Templates ───────────────────────────────────────────
    "expression": ("text", "Predicate logic expression"),
    "predicate_table": ("string", "Target DB table"),
    "predicate_conditions": ("json", "JSON array of filter conditions"),
    "predicate_fields": ("json", "JSON array of fields to select"),
    "order_by_field": ("string", "Field to order results by"),
    "result_limit": ("number", "Max rows to return"),
    "sql_template": ("text", "SQL query template"),
    "template_params": ("json", "JSON array of template parameters"),
    # ── Synonyms / Intents ────────────────────────────────────────────────────
    "term": ("string", "Natural language term"),
    "maps_to": ("string", "Entity or concept it maps to"),
    "synonym_type": ("string", "Type: table/column/concept/action"),
    "intent_name": ("string", "Intent identifier"),
    "example_questions": ("json", "JSON array of example questions"),
    "target_predicate": ("string", "Predicate this intent maps to"),
}


async def _seed_attributes(session: AsyncSession) -> dict[str, Attribute]:
    """Create and persist all Attribute entities."""
    attr_objects: dict[str, Attribute] = {}
    for attr_name, (data_type, desc) in ATTRIBUTES.items():
        attr = Attribute(
            attribute_id=uuid.uuid4(),
            attribute_name=attr_name,
            data_type=data_type,
            description=desc,
        )
        attr_objects[attr_name] = attr
    session.add_all(list(attr_objects.values()))
    await session.flush()
    logger.info("attributes_created", count=len(attr_objects))
    return attr_objects


def _seed_bank(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build the bank entity and attributes."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []

    bank = make_entity(
        "NovBank International",
        "bank",
        "Full-service international bank with Nepal operations",
    )
    entities_to_add.append(bank)
    values_to_add.extend([
        make_value(bank, attr_objects["swift_code"], string_value="NOVBUS33XXX"),
        make_value(bank, attr_objects["headquarters"], string_value="New York, USA"),
        make_value(bank, attr_objects["support_phone"], string_value="+1-800-668-2265"),
        make_value(
            bank, attr_objects["support_email"], string_value="support@novbank.com"
        ),
        make_value(bank, attr_objects["established_year"], string_value="1998"),
        make_value(bank, attr_objects["total_branches"], number_value=247),
        make_value(
            bank,
            attr_objects["regulatory_body"],
            string_value="Federal Reserve, FDIC, Nepal Rastra Bank",
        ),
        make_value(bank, attr_objects["is_active"], boolean_value=True),
    ])
    logger.info("bank_created")
    return entities_to_add, values_to_add


def _seed_branches(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build branch entities and attributes."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    branches = [
        # (name, city, district, country, code, manager, address, phone)
        (
            "New York Main Branch",
            "New York",
            "Manhattan",
            "USA",
            "BR-001",
            "David Morgan",
            "100 Wall Street, New York, NY 10005",
            "+1-212-555-0100",
        ),
        (
            "Kathmandu Main Branch",
            "Kathmandu",
            "Kathmandu",
            "Nepal",
            "BR-002",
            "Rajesh Shrestha",
            "Dharmapath, Kathmandu 44600, Nepal",
            "+977-1-4444567",
        ),
        (
            "Pokhara Branch",
            "Pokhara",
            "Kaski",
            "Nepal",
            "BR-003",
            "Sushila Gurung",
            "Lakeside Road, Pokhara 33700, Nepal",
            "+977-61-523456",
        ),
        (
            "Lalitpur Branch",
            "Lalitpur",
            "Lalitpur",
            "Nepal",
            "BR-004",
            "Binod Maharjan",
            "Mangalbazar, Lalitpur 44700, Nepal",
            "+977-1-5555123",
        ),
        (
            "Bhaktapur Branch",
            "Bhaktapur",
            "Bhaktapur",
            "Nepal",
            "BR-005",
            "Pramila Karmacharya",
            "Suryamadhi Marg, Bhaktapur 44800, Nepal",
            "+977-1-6613456",
        ),
        (
            "Biratnagar Branch",
            "Biratnagar",
            "Morang",
            "Nepal",
            "BR-006",
            "Suresh Yadav",
            "Main Road, Biratnagar 56613, Nepal",
            "+977-21-523789",
        ),
        (
            "Lagos Branch",
            "Lagos",
            "Lagos Island",
            "Nigeria",
            "BR-007",
            "Chioma Obi",
            "Victoria Island, Lagos 101241, Nigeria",
            "+234-1-555-0200",
        ),
    ]
    for branch_name, city, district, country, code, manager, address, phone in branches:
        branch_entity = make_entity(branch_name, "branch", f"NovBank {city} branch")
        entities_to_add.append(branch_entity)
        values_to_add.extend([
            make_value(branch_entity, attr_objects["city"], string_value=city),
            make_value(branch_entity, attr_objects["address_district"], string_value=district),
            make_value(branch_entity, attr_objects["country"], string_value=country),
            make_value(branch_entity, attr_objects["branch_code"], string_value=code),
            make_value(branch_entity, attr_objects["branch_manager"], string_value=manager),
            make_value(branch_entity, attr_objects["branch_address"], string_value=address),
            make_value(branch_entity, attr_objects["branch_phone"], string_value=phone),
            make_value(branch_entity, attr_objects["is_active"], boolean_value=True),
        ])
    logger.info("branches_created", count=len(branches))
    return entities_to_add, values_to_add


def _seed_customers(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build customer entities and attributes."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    customers_data = [
        # ── Nepali customers ──────────────────────────────────────────────
        (
            "Aarav Sharma",
            "aarav.sharma@gmail.com",
            "+977-9801234567",
            "Kathmandu",
            "Kathmandu",
            "Bagmati Province",
            "Nepal",
            "verified",
            "2023-03-15",
            "low",
            "Software Engineer",
            "Baluwatar, Ward 4",
            "2021-06-10",
            "Nepali",
            "Kathmandu Main Branch",
        ),
        (
            "Priya Sharma",
            "priya.sharma@email.com",
            "+977-9851122334",
            "Kathmandu",
            "Kathmandu",
            "Bagmati Province",
            "Nepal",
            "verified",
            "2022-11-20",
            "low",
            "Doctor",
            "Maharajgunj, Ward 3",
            "2020-04-01",
            "Nepali",
            "Kathmandu Main Branch",
        ),
        (
            "Rohan Adhikari",
            "rohan.adhikari@outlook.com",
            "+977-9841123456",
            "Lalitpur",
            "Lalitpur",
            "Bagmati Province",
            "Nepal",
            "verified",
            "2024-01-10",
            "low",
            "Civil Engineer",
            "Pulchowk, Ward 7",
            "2022-09-15",
            "Nepali",
            "Lalitpur Branch",
        ),
        (
            "Sita Thapa",
            "sita.thapa@email.com",
            "+977-9851223344",
            "Pokhara",
            "Kaski",
            "Gandaki Province",
            "Nepal",
            "verified",
            "2023-06-01",
            "low",
            "Teacher",
            "Lakeside-6, Baidam",
            "2019-08-20",
            "Nepali",
            "Pokhara Branch",
        ),
        (
            "Niranjan Shrestha",
            "niranjan.shrestha@email.com",
            "+977-9811223345",
            "Bhaktapur",
            "Bhaktapur",
            "Bagmati Province",
            "Nepal",
            "pending",
            None,
            "medium",
            "Business Owner",
            "Suryamadhi-3, Bhaktapur",
            "2024-05-01",
            "Nepali",
            "Bhaktapur Branch",
        ),
        (
            "Sunita Rai",
            "sunita.rai@gmail.com",
            "+977-9867891234",
            "Biratnagar",
            "Morang",
            "Province No. 1",
            "Nepal",
            "verified",
            "2022-07-18",
            "low",
            "Nurse",
            "Tankisinwari, Ward 12",
            "2021-02-14",
            "Nepali",
            "Biratnagar Branch",
        ),
        (
            "Dipak Gurung",
            "dipak.gurung@yahoo.com",
            "+977-9843456789",
            "Pokhara",
            "Kaski",
            "Gandaki Province",
            "Nepal",
            "verified",
            "2023-09-05",
            "low",
            "Hotel Manager",
            "Sedi Height Road, Ward 16",
            "2020-11-30",
            "Nepali",
            "Pokhara Branch",
        ),
        (
            "Kamala Tamang",
            "kamala.tamang@email.com",
            "+977-9862234567",
            "Lalitpur",
            "Lalitpur",
            "Bagmati Province",
            "Nepal",
            "verified",
            "2021-04-22",
            "low",
            "Fashion Designer",
            "Imadol, Ward 23",
            "2019-03-10",
            "Nepali",
            "Lalitpur Branch",
        ),
        # ── International customers ───────────────────────────────────────
        (
            "James Okonkwo",
            "james.okonkwo@email.com",
            "+234-801-555-0102",
            "Lagos",
            "Lagos Island",
            "Lagos",
            "Nigeria",
            "verified",
            "2022-05-10",
            "medium",
            "Investment Analyst",
            "Victoria Island, Block 4",
            "2020-07-25",
            "English",
            "Lagos Branch",
        ),
        (
            "Emily Chen",
            "emily.chen@email.com",
            "+1-415-555-0105",
            "San Francisco",
            "San Francisco",
            "California",
            "USA",
            "verified",
            "2021-12-01",
            "high",
            "Venture Capitalist",
            "Nob Hill, Pacific Ave 205",
            "2018-06-15",
            "English",
            "New York Main Branch",
        ),
    ]
    customer_entity_map: dict[str, Entity] = {}
    for (
        cust_name,
        email,
        phone,
        city,
        district,
        province,
        country,
        kyc,
        kyc_date,
        risk,
        occupation,
        street,
        since,
        lang,
        cust_branch,
    ) in customers_data:
        customer = make_entity(cust_name, "customer", f"NovBank customer: {occupation}")
        entities_to_add.append(customer)
        customer_entity_map[cust_name] = customer
        cust_values = [
            make_value(customer, attr_objects["email"], string_value=email),
            make_value(customer, attr_objects["phone_number"], string_value=phone),
            make_value(customer, attr_objects["address_city"], string_value=city),
            make_value(
                customer, attr_objects["address_district"], string_value=district
            ),
            make_value(
                customer, attr_objects["address_province"], string_value=province
            ),
            make_value(customer, attr_objects["address_country"], string_value=country),
            make_value(customer, attr_objects["kyc_status"], string_value=kyc),
            make_value(customer, attr_objects["risk_rating"], string_value=risk),
            make_value(customer, attr_objects["occupation"], string_value=occupation),
            make_value(customer, attr_objects["address_street"], string_value=street),
            make_value(customer, attr_objects["customer_since"], string_value=since),
            make_value(customer, attr_objects["preferred_language"], string_value=lang),
            make_value(
                customer, attr_objects["belongs_to_branch"], string_value=cust_branch
            ),
            make_value(customer, attr_objects["is_active"], boolean_value=True),
        ]
        if kyc_date:
            cust_values.append(
                make_value(
                    customer, attr_objects["kyc_verified_date"], string_value=kyc_date
                )
            )
        values_to_add.extend(cust_values)
    logger.info("customers_created", count=len(customers_data))
    return entities_to_add, values_to_add


def _seed_accounts(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build account entities and attributes."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    accounts_data = [
        # Aarav Sharma — 2 accounts
        (
            "ACC-0001001",
            "savings",
            "active",
            "NPR",
            580000.00,
            575000.00,
            0.0500,
            "2021-06-10",
            "2026-07-05",
            5000.00,
            "Aarav Sharma",
            "Kathmandu Main Branch",
        ),
        (
            "ACC-0001002",
            "current",
            "active",
            "NPR",
            120000.00,
            118500.00,
            0.0,
            "2022-01-15",
            "2026-07-07",
            10000.00,
            "Aarav Sharma",
            "Kathmandu Main Branch",
        ),
        # Priya Sharma — 2 accounts (NPR + USD for international payments)
        (
            "ACC-0002001",
            "savings",
            "active",
            "NPR",
            1250000.00,
            1250000.00,
            0.0500,
            "2020-04-01",
            "2026-07-06",
            5000.00,
            "Priya Sharma",
            "Kathmandu Main Branch",
        ),
        (
            "ACC-0002002",
            "fixed_deposit",
            "active",
            "NPR",
            2000000.00,
            0.00,
            0.0875,
            "2024-01-01",
            "2024-01-01",
            0.00,
            "Priya Sharma",
            "Kathmandu Main Branch",
        ),
        # Rohan Adhikari — 1 account
        (
            "ACC-0003001",
            "savings",
            "active",
            "NPR",
            340000.00,
            338000.00,
            0.0500,
            "2022-09-15",
            "2026-07-04",
            5000.00,
            "Rohan Adhikari",
            "Lalitpur Branch",
        ),
        # Sita Thapa — 2 accounts
        (
            "ACC-0004001",
            "savings",
            "active",
            "NPR",
            920000.00,
            920000.00,
            0.0500,
            "2019-08-20",
            "2026-07-06",
            5000.00,
            "Sita Thapa",
            "Pokhara Branch",
        ),
        (
            "ACC-0004002",
            "current",
            "active",
            "NPR",
            80000.00,
            78500.00,
            0.0,
            "2021-03-10",
            "2026-06-30",
            10000.00,
            "Sita Thapa",
            "Pokhara Branch",
        ),
        # Niranjan Shrestha — 1 account
        (
            "ACC-0005001",
            "savings",
            "active",
            "NPR",
            48000.00,
            46000.00,
            0.0350,
            "2024-05-01",
            "2026-06-20",
            2000.00,
            "Niranjan Shrestha",
            "Bhaktapur Branch",
        ),
        # Sunita Rai — 1 account
        (
            "ACC-0006001",
            "savings",
            "active",
            "NPR",
            215000.00,
            215000.00,
            0.0500,
            "2021-02-14",
            "2026-07-03",
            5000.00,
            "Sunita Rai",
            "Biratnagar Branch",
        ),
        # Dipak Gurung — 2 accounts
        (
            "ACC-0007001",
            "savings",
            "active",
            "NPR",
            680000.00,
            678000.00,
            0.0500,
            "2020-11-30",
            "2026-07-01",
            5000.00,
            "Dipak Gurung",
            "Pokhara Branch",
        ),
        (
            "ACC-0007002",
            "current",
            "active",
            "NPR",
            435000.00,
            430000.00,
            0.0,
            "2021-05-10",
            "2026-07-07",
            10000.00,
            "Dipak Gurung",
            "Pokhara Branch",
        ),
        # Kamala Tamang — 1 account
        (
            "ACC-0008001",
            "savings",
            "active",
            "NPR",
            175000.00,
            175000.00,
            0.0500,
            "2019-03-10",
            "2026-07-02",
            5000.00,
            "Kamala Tamang",
            "Lalitpur Branch",
        ),
        # James Okonkwo — 1 account (USD)
        (
            "ACC-0009001",
            "savings",
            "active",
            "USD",
            18500.00,
            18500.00,
            0.0350,
            "2020-07-25",
            "2026-07-05",
            500.00,
            "James Okonkwo",
            "Lagos Branch",
        ),
        # Emily Chen — 2 accounts
        (
            "ACC-0010001",
            "savings",
            "active",
            "USD",
            92000.00,
            92000.00,
            0.0350,
            "2018-06-15",
            "2026-07-06",
            500.00,
            "Emily Chen",
            "New York Main Branch",
        ),
        (
            "ACC-0010002",
            "checking",
            "active",
            "USD",
            28500.00,
            27500.00,
            0.0,
            "2019-02-28",
            "2026-07-07",
            0.00,
            "Emily Chen",
            "New York Main Branch",
        ),
    ]
    for (
        acc_num,
        acc_type,
        status,
        currency,
        balance,
        avail,
        rate,
        opened,
        last_txn,
        min_bal,
        owner,
        acc_branch,
    ) in accounts_data:
        account = make_entity(acc_num, "account", f"{acc_type} account – {owner}")
        entities_to_add.append(account)
        acc_values = [
            make_value(account, attr_objects["account_number"], string_value=acc_num),
            make_value(account, attr_objects["account_type"], string_value=acc_type),
            make_value(account, attr_objects["account_status"], string_value=status),
            make_value(account, attr_objects["currency"], string_value=currency),
            make_value(account, attr_objects["current_balance"], number_value=balance),
            make_value(account, attr_objects["available_balance"], number_value=avail),
            make_value(
                account, attr_objects["account_opened_date"], string_value=opened
            ),
            make_value(
                account, attr_objects["last_transaction_date"], string_value=last_txn
            ),
            make_value(account, attr_objects["minimum_balance"], number_value=min_bal),
            make_value(
                account, attr_objects["belongs_to_customer"], string_value=owner
            ),
            make_value(account, attr_objects["belongs_to_branch"], string_value=acc_branch),
            make_value(account, attr_objects["is_active"], boolean_value=True),
        ]
        if rate > 0:
            acc_values.append(
                make_value(account, attr_objects["interest_rate"], number_value=rate)
            )
        values_to_add.extend(acc_values)
    logger.info("accounts_created", count=len(accounts_data))
    return entities_to_add, values_to_add


def _seed_loans(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build loan entities and attributes."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    loans_data = [
        # Aarav Sharma — home loan
        (
            "LN-0001001",
            "mortgage",
            6500000.00,
            5820000.00,
            0.0875,
            "active",
            55000.00,
            240,
            "2021-08-01",
            "2041-08-01",
            "2026-08-01",
            "Residential property – Baluwatar",
            "ACC-0001001",
        ),
        # Priya Sharma — personal loan (vehicle)
        (
            "LN-0002001",
            "auto",
            900000.00,
            420000.00,
            0.1100,
            "active",
            22500.00,
            60,
            "2022-06-15",
            "2027-06-15",
            "2026-08-15",
            "2022 Suzuki Swift – NP 1 KHA 1234",
            "ACC-0002001",
        ),
        # Rohan Adhikari — personal loan (home renovation)
        (
            "LN-0003001",
            "personal",
            500000.00,
            380000.00,
            0.1250,
            "active",
            12500.00,
            48,
            "2023-01-01",
            "2027-01-01",
            "2026-08-01",
            "None",
            "ACC-0003001",
        ),
        # Sita Thapa — business loan
        (
            "LN-0004001",
            "business",
            2000000.00,
            1750000.00,
            0.1000,
            "active",
            42000.00,
            60,
            "2022-03-10",
            "2027-03-10",
            "2026-08-10",
            "Commercial property – Lakeside-6",
            "ACC-0004001",
        ),
        # Sita Thapa — education loan for child
        (
            "LN-0004002",
            "education",
            400000.00,
            400000.00,
            0.0600,
            "active",
            6500.00,
            84,
            "2024-09-01",
            "2031-09-01",
            "2026-09-01",
            "None",
            "ACC-0004002",
        ),
        # Niranjan Shrestha — personal loan (under review)
        (
            "LN-0005001",
            "personal",
            250000.00,
            250000.00,
            0.1400,
            "defaulted",
            7500.00,
            36,
            "2024-06-01",
            "2027-06-01",
            "2026-08-01",
            "None",
            "ACC-0005001",
        ),
        # Dipak Gurung — hotel expansion (business loan)
        (
            "LN-0007001",
            "business",
            5000000.00,
            4100000.00,
            0.0950,
            "active",
            95000.00,
            84,
            "2021-01-15",
            "2028-01-15",
            "2026-08-15",
            "Commercial property – Pokhara Lakeside",
            "ACC-0007002",
        ),
        # Kamala Tamang — personal loan
        (
            "LN-0008001",
            "personal",
            300000.00,
            180000.00,
            0.1300,
            "overdue",
            9800.00,
            36,
            "2023-07-01",
            "2026-07-01",
            "2026-07-01",
            "None",
            "ACC-0008001",
        ),
        # Emily Chen — mortgage (paid down significantly)
        (
            "LN-0010001",
            "mortgage",
            850000.00,
            612000.00,
            0.0625,
            "active",
            6200.00,
            360,
            "2018-09-01",
            "2048-09-01",
            "2026-08-01",
            "Residential condo – Nob Hill, SF",
            "ACC-0010001",
        ),
    ]
    for (
        ref,
        ltype,
        principal,
        outstanding,
        lrate,
        status,
        installment,
        term,
        disbursed,
        due,
        next_pay,
        collateral,
        belongs_acc,
    ) in loans_data:
        loan = make_entity(ref, "loan", f"{ltype} loan")
        entities_to_add.append(loan)
        values_to_add.extend([
            make_value(loan, attr_objects["loan_reference"], string_value=ref),
            make_value(loan, attr_objects["loan_type"], string_value=ltype),
            make_value(loan, attr_objects["principal_amount"], number_value=principal),
            make_value(
                loan, attr_objects["outstanding_balance"], number_value=outstanding
            ),
            make_value(loan, attr_objects["interest_rate"], number_value=lrate),
            make_value(loan, attr_objects["loan_status"], string_value=status),
            make_value(
                loan, attr_objects["monthly_installment"], number_value=installment
            ),
            make_value(loan, attr_objects["loan_term_months"], number_value=term),
            make_value(loan, attr_objects["disbursement_date"], string_value=disbursed),
            make_value(loan, attr_objects["due_date"], string_value=due),
            make_value(loan, attr_objects["next_payment_due"], string_value=next_pay),
            make_value(loan, attr_objects["collateral"], string_value=collateral),
            make_value(loan, attr_objects["belongs_to_account"], string_value=belongs_acc),
        ])
    logger.info("loans_created", count=len(loans_data))
    return entities_to_add, values_to_add


def _seed_interest_rates(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build interest rate entities and attributes."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    rates_data = [
        ("SavingsRate_NPR", "savings_account_npr", 5.00, "fixed", "2024-07-01"),
        ("SavingsRate_USD", "savings_account_usd", 3.50, "fixed", "2024-07-01"),
        ("CurrentRate", "current_account", 0.00, "fixed", "2024-07-01"),
        ("FixedDeposit1Yr", "fixed_deposit_1yr", 8.75, "fixed", "2024-07-01"),
        ("FixedDeposit2Yr", "fixed_deposit_2yr", 9.25, "fixed", "2024-07-01"),
        ("PersonalLoanMin", "personal_loan", 11.00, "variable", "2024-07-01"),
        ("PersonalLoanMax", "personal_loan", 15.00, "variable", "2024-07-01"),
        ("MortgageMin", "mortgage_loan", 7.50, "fixed", "2024-07-01"),
        ("MortgageMax", "mortgage_loan", 9.50, "fixed", "2024-07-01"),
        ("AutoLoanMin", "auto_loan", 10.00, "variable", "2024-07-01"),
        ("AutoLoanMax", "auto_loan", 13.00, "variable", "2024-07-01"),
        ("BusinessLoanMin", "business_loan", 9.00, "variable", "2024-07-01"),
        ("BusinessLoanMax", "business_loan", 12.00, "variable", "2024-07-01"),
        ("EducationLoan", "education_loan", 6.00, "fixed", "2024-07-01"),
        ("AgriculturalLoan", "agricultural_loan", 7.00, "fixed", "2024-07-01"),
    ]
    for rate_name, applies_to, rate_val, rate_type, eff_date in rates_data:
        rate_entity = make_entity(
            rate_name, "interest_rate", f"{rate_type} rate for {applies_to}"
        )
        entities_to_add.append(rate_entity)
        values_to_add.extend([
            make_value(rate_entity, attr_objects["rate_value"], number_value=rate_val),
            make_value(rate_entity, attr_objects["rate_unit"], string_value="percent"),
            make_value(rate_entity, attr_objects["applies_to"], string_value=applies_to),
            make_value(rate_entity, attr_objects["rate_type"], string_value=rate_type),
            make_value(rate_entity, attr_objects["effective_date"], string_value=eff_date),
        ])
    logger.info("interest_rates_created", count=len(rates_data))
    return entities_to_add, values_to_add


def _seed_schema_metadata(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build table, column, and relationship metadata entities."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    tables_data = [
        ("customers", "public", "customer_id", "Bank customers with KYC data"),
        ("accounts", "public", "account_id", "Bank accounts owned by customers"),
        ("loans", "public", "loan_id", "Loan products linked to accounts"),
        ("entities", "public", "entity_id", "EAV entities table"),
    ]
    for tbl_name, tbl_schema, pk, desc in tables_data:
        tbl_entity = make_entity(tbl_name, "table", desc)
        entities_to_add.append(tbl_entity)
        values_to_add.extend([
            make_value(tbl_entity, attr_objects["table_name"], string_value=tbl_name),
            make_value(tbl_entity, attr_objects["schema_name"], string_value=tbl_schema),
            make_value(tbl_entity, attr_objects["primary_key"], string_value=pk),
        ])
    logger.info("tables_created", count=len(tables_data))

    # ── Column metadata ────────────────────────────────────────────────────
    #    (entity_name, col_name, table, dtype, nullable, pk, fk, sensitive)
    columns_data = [
        # customers
        ("col_cust_id", "customer_id", "customers", "uuid", False, True, False, False),
        (
            "col_cust_name",
            "full_name",
            "customers",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        ("col_cust_email", "email", "customers", "varchar", False, False, False, False),
        (
            "col_cust_phone",
            "phone_number",
            "customers",
            "varchar",
            True,
            False,
            False,
            False,
        ),
        (
            "col_cust_kyc",
            "kyc_status",
            "customers",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_cust_risk",
            "risk_rating",
            "customers",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_cust_natid",
            "national_id",
            "customers",
            "varchar",
            True,
            False,
            False,
            True,
        ),
        (
            "col_cust_dob",
            "date_of_birth",
            "customers",
            "date",
            True,
            False,
            False,
            True,
        ),
        (
            "col_cust_city",
            "address_city",
            "customers",
            "varchar",
            True,
            False,
            False,
            False,
        ),
        (
            "col_cust_country",
            "address_country",
            "customers",
            "varchar",
            True,
            False,
            False,
            False,
        ),
        (
            "col_cust_branch",
            "belongs_to_branch",
            "customers",
            "varchar",
            True,
            False,
            False,
            False,
        ),
        (
            "col_cust_since",
            "customer_since",
            "customers",
            "varchar",
            True,
            False,
            False,
            False,
        ),
        # accounts
        ("col_acc_id", "account_id", "accounts", "uuid", False, True, False, False),
        (
            "col_acc_cust_id",
            "customer_id",
            "accounts",
            "uuid",
            False,
            False,
            True,
            False,
        ),
        (
            "col_acc_number",
            "account_number",
            "accounts",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_acc_type",
            "account_type",
            "accounts",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_acc_status",
            "account_status",
            "accounts",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_acc_currency",
            "currency",
            "accounts",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_acc_balance",
            "current_balance",
            "accounts",
            "numeric",
            False,
            False,
            False,
            False,
        ),
        (
            "col_acc_avail",
            "available_balance",
            "accounts",
            "numeric",
            False,
            False,
            False,
            False,
        ),
        (
            "col_acc_opened",
            "account_opened_date",
            "accounts",
            "varchar",
            True,
            False,
            False,
            False,
        ),
        (
            "col_acc_min_bal",
            "minimum_balance",
            "accounts",
            "numeric",
            True,
            False,
            False,
            False,
        ),
        # loans
        ("col_loan_id", "loan_id", "loans", "uuid", False, True, False, False),
        ("col_loan_acc_id", "account_id", "loans", "uuid", False, False, True, False),
        (
            "col_loan_ref",
            "loan_reference",
            "loans",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        ("col_loan_type", "loan_type", "loans", "varchar", False, False, False, False),
        (
            "col_loan_principal",
            "principal_amount",
            "loans",
            "numeric",
            False,
            False,
            False,
            False,
        ),
        (
            "col_loan_balance",
            "outstanding_balance",
            "loans",
            "numeric",
            False,
            False,
            False,
            False,
        ),
        (
            "col_loan_status",
            "loan_status",
            "loans",
            "varchar",
            False,
            False,
            False,
            False,
        ),
        (
            "col_loan_install",
            "monthly_installment",
            "loans",
            "numeric",
            True,
            False,
            False,
            False,
        ),
        ("col_loan_due", "due_date", "loans", "varchar", True, False, False, False),
        (
            "col_loan_next_pay",
            "next_payment_due",
            "loans",
            "varchar",
            True,
            False,
            False,
            False,
        ),
    ]
    for (
        col_entity_name,
        col_name,
        belongs_to,
        dtype,
        nullable,
        is_pk,
        is_fk,
        is_sensitive,
    ) in columns_data:
        col = make_entity(col_entity_name, "column")
        entities_to_add.append(col)
        values_to_add.extend([
            make_value(col, attr_objects["column_name"], string_value=col_name),
            make_value(col, attr_objects["column_belongs_to"], string_value=belongs_to),
            make_value(col, attr_objects["data_type"], string_value=dtype),
            make_value(col, attr_objects["is_nullable"], boolean_value=nullable),
            make_value(col, attr_objects["is_primary_key"], boolean_value=is_pk),
            make_value(col, attr_objects["is_foreign_key"], boolean_value=is_fk),
            make_value(col, attr_objects["is_sensitive"], boolean_value=is_sensitive),
        ])
    logger.info("columns_created", count=len(columns_data))

    # ── Relationships ──────────────────────────────────────────────────────
    relationships_data = [
        (
            "accounts_to_customers",
            "accounts",
            "customers",
            "customer_id",
            "many_to_one",
        ),
        ("loans_to_accounts", "loans", "accounts", "account_id", "many_to_one"),
    ]
    for rel_name, source, target, join_col, rel_type in relationships_data:
        rel = make_entity(rel_name, "relationship")
        entities_to_add.append(rel)
        values_to_add.extend([
            make_value(rel, attr_objects["source_table"], string_value=source),
            make_value(rel, attr_objects["target_table"], string_value=target),
            make_value(rel, attr_objects["join_column"], string_value=join_col),
            make_value(rel, attr_objects["relationship_type"], string_value=rel_type),
        ])
    logger.info("relationships_created", count=len(relationships_data))
    return entities_to_add, values_to_add


def _seed_templates_and_synonyms(attr_objects: dict[str, Attribute]) -> tuple[list[Entity], list[EntityValue]]:
    """Build predicate, SQL template, synonym, and intent entities."""
    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []
    predicates_data = [
        {
            "name": "CheckBalance",
            "expression": "Balance(Account, x)",
            "table": "accounts",
            "conditions": [],
            "fields": [
                "account_number",
                "account_type",
                "current_balance",
                "available_balance",
                "currency",
            ],
            "limit": 20,
        },
        {
            "name": "ActiveLoans",
            "expression": "Loan(x) ∧ Active(x)",
            "table": "loans",
            "conditions": [
                {"field": "loan_status", "operator": "eq", "value": "active"}
            ],
            "fields": [
                "loan_reference",
                "loan_type",
                "outstanding_balance",
                "monthly_installment",
                "next_payment_due",
            ],
            "limit": 20,
        },
        {
            "name": "InterestRates",
            "expression": "InterestRate(Product, x)",
            "table": "entities",
            "conditions": [
                {"field": "entity_type", "operator": "eq", "value": "interest_rate"}
            ],
            "fields": ["entity_name", "rate_value", "applies_to", "rate_type"],
            "limit": 30,
        },
        {
            "name": "CustomerKYC",
            "expression": "KYC(Customer, x)",
            "table": "customers",
            "conditions": [],
            "fields": [
                "full_name",
                "kyc_status",
                "risk_rating",
                "address_city",
                "customer_since",
            ],
            "limit": 20,
        },
        {
            "name": "HighBalanceAccounts",
            "expression": "Account(x) ∧ Balance(x) > 500000",
            "table": "accounts",
            "conditions": [
                {"field": "current_balance", "operator": "gte", "value": 500000}
            ],
            "fields": [
                "account_number",
                "account_type",
                "current_balance",
                "currency",
                "belongs_to_customer",
            ],
            "limit": 20,
        },
        {
            "name": "NepaliCustomers",
            "expression": "Customer(x) ∧ Country(x, Nepal)",
            "table": "customers",
            "conditions": [
                {"field": "address_country", "operator": "eq", "value": "Nepal"}
            ],
            "fields": [
                "full_name",
                "address_city",
                "address_district",
                "kyc_status",
                "occupation",
            ],
            "limit": 20,
        },
    ]
    for pred_data in predicates_data:
        pred_entity = make_entity(str(pred_data["name"]), "predicate")
        entities_to_add.append(pred_entity)
        values_to_add.extend([
            make_value(
                pred_entity, attr_objects["expression"], text_value=str(pred_data["expression"])
            ),
            make_value(
                pred_entity, attr_objects["predicate_table"], string_value=str(pred_data["table"])
            ),
            make_value(
                pred_entity,
                attr_objects["predicate_conditions"],
                json_value=json.dumps(pred_data["conditions"]),
            ),
            make_value(
                pred_entity,
                attr_objects["predicate_fields"],
                json_value=json.dumps(pred_data["fields"]),
            ),
            make_value(
                pred_entity, attr_objects["result_limit"], number_value=float(str(pred_data["limit"]))
            ),
        ])
    logger.info("predicates_created", count=len(predicates_data))

    # ── SQL Templates ──────────────────────────────────────────────────────
    sql_templates_data = [
        {
            "name": "GetAccountBalance",
            "sql": "SELECT account_number, account_type, current_balance, available_balance, currency FROM accounts WHERE customer_id = :customer_id",
            "params": ["customer_id"],
        },
        {
            "name": "GetActiveLoans",
            "sql": "SELECT loan_reference, loan_type, outstanding_balance, monthly_installment, next_payment_due FROM loans WHERE account_id = :account_id AND loan_status = 'active'",
            "params": ["account_id"],
        },
        {
            "name": "GetInterestRates",
            "sql": "SELECT entity_name, rate_value, applies_to, rate_type FROM interest_rates ORDER BY applies_to",
            "params": [],
        },
    ]
    for tmpl_data in sql_templates_data:
        tmpl_entity = make_entity(str(tmpl_data["name"]), "sql_template")
        entities_to_add.append(tmpl_entity)
        values_to_add.extend([
            make_value(tmpl_entity, attr_objects["sql_template"], text_value=str(tmpl_data["sql"])),
            make_value(
                tmpl_entity,
                attr_objects["template_params"],
                json_value=json.dumps(tmpl_data["params"]),
            ),
        ])
    logger.info("sql_templates_created", count=len(sql_templates_data))

    # ── Synonyms ───────────────────────────────────────────────────────────
    synonyms_data = [
        # Nepali/local synonyms
        ("syn_khata", "khata", "accounts", "table"),
        ("syn_bachat", "bachat", "savings_account", "concept"),
        ("syn_rinn", "rinn", "loan", "concept"),
        ("syn_byaj", "byaj", "interest_rate", "concept"),
        ("syn_dhan", "dhan", "current_balance", "column"),
        # English synonyms
        ("syn_loan", "loan", "loans", "table"),
        ("syn_mortgage", "mortgage", "mortgage_loan", "concept"),
        ("syn_balance", "balance", "current_balance", "column"),
        ("syn_account", "account", "accounts", "table"),
        ("syn_customer", "customer", "customers", "table"),
        ("syn_rate", "rate", "interest_rate", "concept"),
        ("syn_installment", "installment", "monthly_installment", "column"),
        ("syn_owe", "owe", "outstanding_balance", "column"),
        ("syn_kyc", "kyc", "kyc_status", "column"),
        ("syn_savings", "savings", "savings_account", "concept"),
        ("syn_fd", "fixed deposit", "fixed_deposit_1yr", "concept"),
        ("syn_emi", "emi", "monthly_installment", "column"),
    ]
    for syn_name, term_str, maps_to_str, syn_type_str in synonyms_data:
        syn_entity = make_entity(syn_name, "synonym")
        entities_to_add.append(syn_entity)
        values_to_add.extend([
            make_value(syn_entity, attr_objects["term"], string_value=term_str),
            make_value(syn_entity, attr_objects["maps_to"], string_value=maps_to_str),
            make_value(syn_entity, attr_objects["synonym_type"], string_value=syn_type_str),
        ])
    logger.info("synonyms_created", count=len(synonyms_data))

    # ── Intents ────────────────────────────────────────────────────────────
    intents_data = [
        {
            "name": "check_balance",
            "examples": [
                "What is my account balance?",
                "How much money do I have?",
                "Show my account balance",
                "Mero balance kati cha?",
                "What is my savings balance?",
            ],
            "predicate": "CheckBalance",
        },
        {
            "name": "view_loans",
            "examples": [
                "Do I have any loans?",
                "What is my outstanding loan?",
                "How much do I owe?",
                "What is my EMI?",
                "Mero rinn kati cha?",
                "What is my next payment due date?",
            ],
            "predicate": "ActiveLoans",
        },
        {
            "name": "check_interest_rate",
            "examples": [
                "What is the savings interest rate?",
                "What is the home loan interest rate?",
                "What is the fixed deposit rate?",
                "Byaj dar kati cha?",
                "What is the business loan rate?",
            ],
            "predicate": "InterestRates",
        },
        {
            "name": "check_kyc",
            "examples": [
                "What is my KYC status?",
                "Is my identity verified?",
                "How is my account risk rated?",
                "Mero KYC verify bhayo?",
            ],
            "predicate": "CustomerKYC",
        },
        {
            "name": "high_balance_customers",
            "examples": [
                "Which accounts have balance above 500000?",
                "Show high balance accounts",
                "Who are the biggest depositors?",
            ],
            "predicate": "HighBalanceAccounts",
        },
        {
            "name": "nepali_customers",
            "examples": [
                "How many Nepali customers do we have?",
                "Show all Nepal customers",
                "List customers from Nepal",
                "Nepal ka customers ko list",
            ],
            "predicate": "NepaliCustomers",
        },
    ]
    for intent_data in intents_data:
        intent_entity = make_entity(str(intent_data["name"]), "intent")
        entities_to_add.append(intent_entity)
        values_to_add.extend([
            make_value(
                intent_entity, attr_objects["intent_name"], string_value=str(intent_data["name"])
            ),
            make_value(
                intent_entity,
                attr_objects["example_questions"],
                json_value=json.dumps(intent_data["examples"]),
            ),
            make_value(
                intent_entity,
                attr_objects["target_predicate"],
                string_value=str(intent_data["predicate"]),
            ),
        ])
    logger.info("intents_created", count=len(intents_data))
    return entities_to_add, values_to_add


async def seed_database(session: AsyncSession) -> None:
    """Seed all EAV data. Safe to call on every startup — skips if data exists."""
    existing_count = await session.scalar(select(func.count()).select_from(Entity))
    if existing_count and existing_count > 0:
        logger.info("eav_seed_skipped", existing_entities=existing_count)
        return

    attr_objects = await _seed_attributes(session)

    entities_to_add: list[Entity] = []
    values_to_add: list[EntityValue] = []

    for builder in (
        _seed_bank,
        _seed_branches,
        _seed_customers,
        _seed_accounts,
        _seed_loans,
        _seed_interest_rates,
        _seed_schema_metadata,
        _seed_templates_and_synonyms,
    ):
        e_list, v_list = builder(attr_objects)
        entities_to_add.extend(e_list)
        values_to_add.extend(v_list)

    session.add_all(entities_to_add)
    session.add_all(values_to_add)
    await session.commit()
    logger.info(
        "eav_seed_completed",
        total_attributes=len(ATTRIBUTES),
        total_entities=len(entities_to_add),
        total_values=len(values_to_add),
    )


if __name__ == "__main__":
    import asyncio
    import sys

    from app.db.base import Base, async_engine, async_session_factory

    async def main() -> None:
        if "--reset" in sys.argv:
            async with async_engine.begin() as conn:
                await conn.run_sync(Base.metadata.drop_all)
                await conn.run_sync(Base.metadata.create_all)
        async with async_session_factory() as session:
            await seed_database(session)

    asyncio.run(main())

