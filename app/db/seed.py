"""Seed the EAV database with banking domain data."""

import uuid
import json
from datetime import datetime, timezone
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models.eav import Entity, Attribute, EntityValue
from app.core.logging import get_logger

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
    "name":                   ("string",  "Display name"),
    "description":            ("text",    "Human readable description"),
    "is_active":              ("boolean", "Whether this entity is active"),
    "created_at":             ("date",    "Creation timestamp"),
    "swift_code":             ("string",  "SWIFT/BIC code"),
    "headquarters":           ("string",  "Physical headquarters location"),
    "support_phone":          ("string",  "Customer support phone number"),
    "support_email":          ("string",  "Customer support email"),
    "established_year":       ("string",  "Year bank was established"),
    "total_branches":         ("number",  "Total number of branches"),
    "regulatory_body":        ("string",  "Primary regulatory bodies"),
    "branch_code":            ("string",  "Unique branch code"),
    "city":                   ("string",  "City location"),
    "country":                ("string",  "Country location"),
    "email":                  ("string",  "Email address"),
    "phone_number":           ("string",  "Phone number"),
    "date_of_birth":          ("date",    "Date of birth"),
    "national_id":            ("string",  "National ID SENSITIVE"),
    "kyc_status":             ("string",  "KYC status"),
    "risk_rating":            ("string",  "Risk rating"),
    "address_city":           ("string",  "Customer city"),
    "address_country":        ("string",  "Customer country"),
    "account_number":         ("string",  "Unique account number"),
    "account_type":           ("string",  "savings/checking/loan"),
    "account_status":         ("string",  "active/dormant/closed/frozen"),
    "currency":               ("string",  "ISO 4217 currency code"),
    "current_balance":        ("number",  "Current account balance"),
    "available_balance":      ("number",  "Available balance"),
    "interest_rate":          ("number",  "Annual interest rate"),
    "belongs_to_customer":    ("string",  "Customer this account belongs to"),
    "loan_reference":         ("string",  "Unique loan reference"),
    "loan_type":              ("string",  "personal/mortgage/auto/business/education"),
    "principal_amount":       ("number",  "Original loan amount"),
    "outstanding_balance":    ("number",  "Remaining balance"),
    "loan_status":            ("string",  "active/paid_off/defaulted/restructured"),
    "monthly_installment":    ("number",  "Monthly repayment amount"),
    "due_date":               ("string",  "Final loan due date"),
    "next_payment_due":       ("string",  "Next payment due date"),
    "belongs_to_account":     ("string",  "Account this loan belongs to"),
    "rate_value":             ("number",  "Interest rate percentage"),
    "rate_unit":              ("string",  "Unit: percent/basis_points"),
    "applies_to":             ("string",  "Product this rate applies to"),
    "rate_type":              ("string",  "fixed/variable/tiered"),
    "schema_name":            ("string",  "PostgreSQL schema name"),
    "table_name":             ("string",  "Database table name"),
    "primary_key":            ("string",  "Primary key column name"),
    "row_count_estimate":     ("number",  "Estimated number of rows"),
    "column_name":            ("string",  "Column name in table"),
    "data_type":              ("string",  "SQL data type"),
    "is_nullable":            ("boolean", "Whether column allows null"),
    "is_primary_key":         ("boolean", "Whether column is primary key"),
    "is_foreign_key":         ("boolean", "Whether column is foreign key"),
    "column_belongs_to":      ("string",  "Table this column belongs to"),
    "is_sensitive":           ("boolean", "Whether column contains PII"),
    "source_table":           ("string",  "Source table in join"),
    "target_table":           ("string",  "Target table in join"),
    "join_column":            ("string",  "Column used for join"),
    "relationship_type":      ("string",  "one_to_many/many_to_one"),
    "expression":             ("text",    "Predicate logic expression"),
    "predicate_table":        ("string",  "Target DB table"),
    "predicate_conditions":   ("json",    "JSON array of filter conditions"),
    "predicate_fields":       ("json",    "JSON array of fields to select"),
    "order_by_field":         ("string",  "Field to order results by"),
    "result_limit":           ("number",  "Max rows to return"),
    "sql_template":           ("text",    "SQL query template"),
    "template_params":        ("json",    "JSON array of template parameters"),
    "term":                   ("string",  "Natural language term"),
    "maps_to":                ("string",  "Entity or concept it maps to"),
    "synonym_type":           ("string",  "Type: table/column/concept/action"),
    "intent_name":            ("string",  "Intent identifier"),
    "example_questions":      ("json",    "JSON array of example questions"),
    "target_predicate":       ("string",  "Predicate this intent maps to"),
}


async def seed_database(session: AsyncSession) -> None:
    """Seed all EAV data. Safe to call on every startup."""

    # Check by counting entities — if any exist skip entirely
    existing_count = await session.scalar(
        select(func.count()).select_from(Entity)
    )
    if existing_count and existing_count > 0:
        logger.info("eav_seed_skipped", existing_entities=existing_count)
        return

    # ── Attributes ─────────────────────────────────────────────────────────
    attr_objects: dict[str, Attribute] = {}
    for attr_name, (data_type, desc) in ATTRIBUTES.items():
        attr = Attribute(
            attribute_id=uuid.uuid4(),
            attribute_name=attr_name,
            data_type=data_type,
            description=desc,
        )
        attr_objects[attr_name] = attr
        session.add(attr)
    await session.flush()
    logger.info("attributes_created", count=len(attr_objects))

    # ── Bank ───────────────────────────────────────────────────────────────
    bank = make_entity("NovBank International", "bank")
    session.add(bank)
    await session.flush()
    for v in [
        make_value(bank, attr_objects["swift_code"],       string_value="NOVBUS33XXX"),
        make_value(bank, attr_objects["headquarters"],     string_value="New York, USA"),
        make_value(bank, attr_objects["support_phone"],    string_value="+1-800-NOVBANK"),
        make_value(bank, attr_objects["support_email"],    string_value="support@novbank.com"),
        make_value(bank, attr_objects["established_year"], string_value="1998"),
        make_value(bank, attr_objects["total_branches"],   number_value=247),
        make_value(bank, attr_objects["regulatory_body"],  string_value="Federal Reserve, FDIC"),
        make_value(bank, attr_objects["is_active"],        boolean_value=True),
    ]:
        session.add(v)
    await session.flush()
    logger.info("bank_created")

    # ── Branches ───────────────────────────────────────────────────────────
    branches = [
        ("Downtown Branch",   "New York",   "USA",     "BR-001"),
        ("Kathmandu Branch",  "Kathmandu",  "Nepal",   "BR-002"),
        ("Lagos Branch",      "Lagos",      "Nigeria", "BR-003"),
    ]
    for branch_name, city, country, code in branches:
        branch = make_entity(branch_name, "branch")
        session.add(branch)
        await session.flush()
        for v in [
            make_value(branch, attr_objects["city"],        string_value=city),
            make_value(branch, attr_objects["country"],     string_value=country),
            make_value(branch, attr_objects["branch_code"], string_value=code),
            make_value(branch, attr_objects["is_active"],   boolean_value=True),
        ]:
            session.add(v)
        await session.flush()
    logger.info("branches_created", count=len(branches))

    # ── Customers ──────────────────────────────────────────────────────────
    customers_data = [
        ("Sarah Mitchell",  "sarah.mitchell@email.com",  "+1-555-0101",       "New York",    "USA",     "verified", "low"),
        ("James Okonkwo",   "james.okonkwo@email.com",   "+1-555-0102",       "Lagos",       "Nigeria", "verified", "medium"),
        ("Priya Sharma",    "priya.sharma@email.com",    "+977-9801234567",   "Kathmandu",   "Nepal",   "verified", "low"),
        ("Carlos Rivera",   "carlos.rivera@email.com",   "+1-555-0104",       "Mexico City", "Mexico",  "pending",  "low"),
        ("Emily Chen",      "emily.chen@email.com",      "+1-555-0105",       "San Francisco","USA",    "verified", "high"),
    ]
    for cust_name, email, phone, city, country, kyc, risk in customers_data:
        customer = make_entity(cust_name, "customer")
        session.add(customer)
        await session.flush()
        for v in [
            make_value(customer, attr_objects["email"],          string_value=email),
            make_value(customer, attr_objects["phone_number"],   string_value=phone),
            make_value(customer, attr_objects["address_city"],   string_value=city),
            make_value(customer, attr_objects["address_country"],string_value=country),
            make_value(customer, attr_objects["kyc_status"],     string_value=kyc),
            make_value(customer, attr_objects["risk_rating"],    string_value=risk),
            make_value(customer, attr_objects["is_active"],      boolean_value=True),
        ]:
            session.add(v)
        await session.flush()
    logger.info("customers_created", count=len(customers_data))

    # ── Accounts ───────────────────────────────────────────────────────────
    accounts_data = [
        ("ACC-0001001", "savings",  "active",  "USD", 12450.00, 12450.00, 0.0350, "Sarah Mitchell"),
        ("ACC-0001002", "checking", "active",  "USD",  3200.00,  3200.00, None,   "Sarah Mitchell"),
        ("ACC-0002001", "savings",  "active",  "USD",  8750.00,  8750.00, 0.0350, "James Okonkwo"),
        ("ACC-0003001", "checking", "active",  "NPR",450000.00,450000.00, None,   "Priya Sharma"),
        ("ACC-0004001", "savings",  "dormant", "USD",   980.00,   980.00, 0.0200, "Carlos Rivera"),
        ("ACC-0005001", "checking", "active",  "USD", 15800.00, 15800.00, None,   "Emily Chen"),
    ]
    for acc_num, acc_type, status, currency, balance, avail, rate, owner in accounts_data:
        account = make_entity(acc_num, "account")
        session.add(account)
        await session.flush()
        values = [
            make_value(account, attr_objects["account_number"],     string_value=acc_num),
            make_value(account, attr_objects["account_type"],       string_value=acc_type),
            make_value(account, attr_objects["account_status"],     string_value=status),
            make_value(account, attr_objects["currency"],           string_value=currency),
            make_value(account, attr_objects["current_balance"],    number_value=balance),
            make_value(account, attr_objects["available_balance"],  number_value=avail),
            make_value(account, attr_objects["belongs_to_customer"],string_value=owner),
        ]
        if rate is not None:
            values.append(
                make_value(account, attr_objects["interest_rate"], number_value=rate)
            )
        for v in values:
            session.add(v)
        await session.flush()
    logger.info("accounts_created", count=len(accounts_data))

    # ── Loans ──────────────────────────────────────────────────────────────
    loans_data = [
        ("LN-0002001", "personal", 15000.00, 14550.00, 0.0850, "active", 450.00,  "2027-06-01", "2024-08-01", "ACC-0002001"),
        ("LN-0005001", "mortgage", 250000.00,237500.00, 0.0675, "active", 1850.00, "2053-01-15", "2024-07-15", "ACC-0005001"),
    ]
    for ref, ltype, principal, outstanding, rate, status, installment, due, next_pay, account in loans_data:
        loan = make_entity(ref, "loan")
        session.add(loan)
        await session.flush()
        for v in [
            make_value(loan, attr_objects["loan_reference"],     string_value=ref),
            make_value(loan, attr_objects["loan_type"],          string_value=ltype),
            make_value(loan, attr_objects["principal_amount"],   number_value=principal),
            make_value(loan, attr_objects["outstanding_balance"],number_value=outstanding),
            make_value(loan, attr_objects["interest_rate"],      number_value=rate),
            make_value(loan, attr_objects["loan_status"],        string_value=status),
            make_value(loan, attr_objects["monthly_installment"],number_value=installment),
            make_value(loan, attr_objects["due_date"],           string_value=due),
            make_value(loan, attr_objects["next_payment_due"],   string_value=next_pay),
            make_value(loan, attr_objects["belongs_to_account"], string_value=account),
        ]:
            session.add(v)
        await session.flush()
    logger.info("loans_created", count=len(loans_data))

    # ── Interest Rates ─────────────────────────────────────────────────────
    rates_data = [
        ("SavingsRate",     "savings_account", 3.50,  "fixed"),
        ("CheckingRate",    "checking_account",0.00,  "fixed"),
        ("PersonalLoanMin", "personal_loan",   7.50,  "variable"),
        ("PersonalLoanMax", "personal_loan",   14.00, "variable"),
        ("MortgageMin",     "mortgage_loan",   5.50,  "fixed"),
        ("MortgageMax",     "mortgage_loan",   8.00,  "fixed"),
        ("AutoLoanMin",     "auto_loan",       6.00,  "variable"),
        ("EducationLoan",   "education_loan",  5.00,  "fixed"),
    ]
    for rate_name, applies_to, rate_val, rate_type in rates_data:
        rate = make_entity(rate_name, "interest_rate")
        session.add(rate)
        await session.flush()
        for v in [
            make_value(rate, attr_objects["rate_value"],  number_value=rate_val),
            make_value(rate, attr_objects["rate_unit"],   string_value="percent"),
            make_value(rate, attr_objects["applies_to"],  string_value=applies_to),
            make_value(rate, attr_objects["rate_type"],   string_value=rate_type),
        ]:
            session.add(v)
        await session.flush()
    logger.info("interest_rates_created", count=len(rates_data))

    # ── Table metadata ─────────────────────────────────────────────────────
    tables_data = [
        ("customers",  "public", "customer_id", "Bank customers with KYC data"),
        ("accounts",   "public", "account_id",  "Bank accounts owned by customers"),
        ("loans",      "public", "loan_id",     "Loan products linked to customers"),
        ("entities",   "public", "entity_id",   "EAV entities table"),
    ]
    for tbl_name, schema, pk, desc in tables_data:
        table = make_entity(tbl_name, "table", desc)
        session.add(table)
        await session.flush()
        for v in [
            make_value(table, attr_objects["table_name"],  string_value=tbl_name),
            make_value(table, attr_objects["schema_name"], string_value=schema),
            make_value(table, attr_objects["primary_key"], string_value=pk),
        ]:
            session.add(v)
        await session.flush()
    logger.info("tables_created", count=len(tables_data))

    # ── Column metadata ────────────────────────────────────────────────────
    columns_data = [
        ("col_cust_id",      "customer_id",       "customers", "uuid",    False, True,  False, False),
        ("col_cust_name",    "full_name",          "customers", "varchar", False, False, False, False),
        ("col_cust_email",   "email",              "customers", "varchar", False, False, False, False),
        ("col_cust_kyc",     "kyc_status",         "customers", "varchar", False, False, False, False),
        ("col_cust_natid",   "national_id",        "customers", "varchar", False, False, False, True),
        ("col_cust_dob",     "date_of_birth",      "customers", "date",    False, False, False, True),
        ("col_cust_risk",    "risk_rating",        "customers", "varchar", False, False, False, False),
        ("col_acc_id",       "account_id",         "accounts",  "uuid",    False, True,  False, False),
        ("col_acc_cust_id",  "customer_id",        "accounts",  "uuid",    False, False, True,  False),
        ("col_acc_number",   "account_number",     "accounts",  "varchar", False, False, False, False),
        ("col_acc_type",     "account_type",       "accounts",  "varchar", False, False, False, False),
        ("col_acc_balance",  "current_balance",    "accounts",  "numeric", False, False, False, False),
        ("col_loan_id",      "loan_id",            "loans",     "uuid",    False, True,  False, False),
        ("col_loan_cust_id", "customer_id",        "loans",     "uuid",    False, False, True,  False),
        ("col_loan_ref",     "loan_reference",     "loans",     "varchar", False, False, False, False),
        ("col_loan_type",    "loan_type",          "loans",     "varchar", False, False, False, False),
        ("col_loan_balance", "outstanding_balance","loans",     "numeric", False, False, False, False),
        ("col_loan_status",  "loan_status",        "loans",     "varchar", False, False, False, False),
    ]
    for col_entity_name, col_name, belongs_to, dtype, nullable, is_pk, is_fk, is_sensitive in columns_data:
        col = make_entity(col_entity_name, "column")
        session.add(col)
        await session.flush()
        for v in [
            make_value(col, attr_objects["column_name"],     string_value=col_name),
            make_value(col, attr_objects["column_belongs_to"],string_value=belongs_to),
            make_value(col, attr_objects["data_type"],       string_value=dtype),
            make_value(col, attr_objects["is_nullable"],     boolean_value=nullable),
            make_value(col, attr_objects["is_primary_key"],  boolean_value=is_pk),
            make_value(col, attr_objects["is_foreign_key"],  boolean_value=is_fk),
            make_value(col, attr_objects["is_sensitive"],    boolean_value=is_sensitive),
        ]:
            session.add(v)
        await session.flush()
    logger.info("columns_created", count=len(columns_data))

    # ── Relationships ──────────────────────────────────────────────────────
    relationships_data = [
        ("accounts_to_customers", "accounts", "customers", "customer_id", "many_to_one"),
        ("loans_to_customers",    "loans",    "customers", "customer_id", "many_to_one"),
    ]
    for rel_name, source, target, join_col, rel_type in relationships_data:
        rel = make_entity(rel_name, "relationship")
        session.add(rel)
        await session.flush()
        for v in [
            make_value(rel, attr_objects["source_table"],      string_value=source),
            make_value(rel, attr_objects["target_table"],      string_value=target),
            make_value(rel, attr_objects["join_column"],       string_value=join_col),
            make_value(rel, attr_objects["relationship_type"], string_value=rel_type),
        ]:
            session.add(v)
        await session.flush()
    logger.info("relationships_created", count=len(relationships_data))

    # ── Predicates ─────────────────────────────────────────────────────────
    predicates_data = [
        {
            "name": "CheckBalance",
            "expression": "Balance(Account, x)",
            "table": "accounts",
            "conditions": [],
            "fields": ["account_number", "account_type", "current_balance", "available_balance", "currency"],
            "limit": 10,
        },
        {
            "name": "ActiveLoans",
            "expression": "Loan(x) ∧ Active(x)",
            "table": "loans",
            "conditions": [{"field": "loan_status", "operator": "eq", "value": "active"}],
            "fields": ["loan_reference", "loan_type", "outstanding_balance", "monthly_installment", "next_payment_due"],
            "limit": 10,
        },
        {
            "name": "InterestRate",
            "expression": "InterestRate(Product, x)",
            "table": "entities",
            "conditions": [{"field": "entity_type", "operator": "eq", "value": "interest_rate"}],
            "fields": ["entity_name", "rate_value", "applies_to"],
            "limit": 20,
        },
        {
            "name": "CustomerKYC",
            "expression": "KYC(Customer, x)",
            "table": "customers",
            "conditions": [],
            "fields": ["full_name", "kyc_status", "risk_rating", "address_city"],
            "limit": 10,
        },
    ]
    for pred_data in predicates_data:
        pred = make_entity(pred_data["name"], "predicate")
        session.add(pred)
        await session.flush()
        for v in [
            make_value(pred, attr_objects["expression"],          text_value=pred_data["expression"]),
            make_value(pred, attr_objects["predicate_table"],     string_value=pred_data["table"]),
            make_value(pred, attr_objects["predicate_conditions"],json_value=json.dumps(pred_data["conditions"])),
            make_value(pred, attr_objects["predicate_fields"],    json_value=json.dumps(pred_data["fields"])),
            make_value(pred, attr_objects["result_limit"],        number_value=pred_data["limit"]),
        ]:
            session.add(v)
        await session.flush()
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
            "sql": "SELECT loan_reference, loan_type, outstanding_balance, monthly_installment, next_payment_due FROM loans WHERE customer_id = :customer_id AND loan_status = 'active'",
            "params": ["customer_id"],
        },
        {
            "name": "GetInterestRates",
            "sql": "SELECT e.entity_name, ev.number_value as rate FROM entity_values ev JOIN entities e ON ev.entity_id = e.entity_id WHERE e.entity_type = 'interest_rate'",
            "params": [],
        },
    ]
    for tmpl_data in sql_templates_data:
        tmpl = make_entity(tmpl_data["name"], "sql_template")
        session.add(tmpl)
        await session.flush()
        for v in [
            make_value(tmpl, attr_objects["sql_template"],   text_value=tmpl_data["sql"]),
            make_value(tmpl, attr_objects["template_params"],json_value=json.dumps(tmpl_data["params"])),
        ]:
            session.add(v)
        await session.flush()
    logger.info("sql_templates_created", count=len(sql_templates_data))

    # ── Synonyms ───────────────────────────────────────────────────────────
    synonyms_data = [
        ("syn_loan",        "loan",         "LoanProduct",         "concept"),
        ("syn_mortgage",    "mortgage",     "mortgage_loan",       "concept"),
        ("syn_balance",     "balance",      "current_balance",     "column"),
        ("syn_account",     "account",      "accounts",            "table"),
        ("syn_customer",    "customer",     "customers",           "table"),
        ("syn_rate",        "rate",         "interest_rate",       "concept"),
        ("syn_installment", "installment",  "monthly_installment", "column"),
        ("syn_owe",         "owe",          "outstanding_balance", "column"),
        ("syn_kyc",         "kyc",          "kyc_status",          "column"),
        ("syn_fee",         "transfer fee", "wire_transfer",       "concept"),
    ]
    for syn_name, term, maps_to, syn_type in synonyms_data:
        syn = make_entity(syn_name, "synonym")
        session.add(syn)
        await session.flush()
        for v in [
            make_value(syn, attr_objects["term"],         string_value=term),
            make_value(syn, attr_objects["maps_to"],      string_value=maps_to),
            make_value(syn, attr_objects["synonym_type"], string_value=syn_type),
        ]:
            session.add(v)
        await session.flush()
    logger.info("synonyms_created", count=len(synonyms_data))

    # ── Intents ────────────────────────────────────────────────────────────
    intents_data = [
        {
            "name": "check_balance",
            "examples": ["What is my balance?", "How much money do I have?", "Show my account balance"],
            "predicate": "CheckBalance",
        },
        {
            "name": "view_loans",
            "examples": ["Do I have any loans?", "What is my outstanding loan?", "How much do I owe?"],
            "predicate": "ActiveLoans",
        },
        {
            "name": "check_interest_rate",
            "examples": ["What is the savings rate?", "What is the home loan interest rate?"],
            "predicate": "InterestRate",
        },
        {
            "name": "check_kyc",
            "examples": ["What is my KYC status?", "Is my identity verified?"],
            "predicate": "CustomerKYC",
        },
    ]
    for intent_data in intents_data:
        intent = make_entity(intent_data["name"], "intent")
        session.add(intent)
        await session.flush()
        for v in [
            make_value(intent, attr_objects["intent_name"],       string_value=intent_data["name"]),
            make_value(intent, attr_objects["example_questions"], json_value=json.dumps(intent_data["examples"])),
            make_value(intent, attr_objects["target_predicate"],  string_value=intent_data["predicate"]),
        ]:
            session.add(v)
        await session.flush()
    logger.info("intents_created", count=len(intents_data))

    await session.commit()
    logger.info(
        "eav_seed_completed",
        total_attributes=len(ATTRIBUTES),
        entity_types=["bank","branch","customer","account","loan",
                      "interest_rate","table","column","relationship",
                      "predicate","sql_template","synonym","intent"],
    )
