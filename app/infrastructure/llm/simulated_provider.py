from __future__ import annotations

import re
from collections.abc import AsyncIterator

from app.domain.predicates import (
    ComparisonOperator,
    FilterCondition,
    PredicateExpression,
    QueryResult,
)
from app.infrastructure.llm.base import LLMProvider


class SimulatedProvider(LLMProvider):
    """
    A simulated, rule-based LLM provider for development/offline fallback.
    Parses natural language questions into valid PredicateExpressions using keyword patterns,
    and constructs human-friendly responses from DB query results.
    """

    async def generate_predicate(
        self, question: str, schema: str
    ) -> PredicateExpression | None:
        q = question.lower().strip()

        # Greetings or general chat (out of scope for database)
        if any(
            greet in q
            for greet in [
                "hello",
                "hi ",
                "hey",
                "who are you",
                "help",
                "good morning",
                "good afternoon",
            ]
        ):
            return None
        if any(
            oos in q for oos in ["capital of", "weather", "translate", "convert temp"]
        ):
            return None

        # 1. Loans Table Queries
        if "loan" in q or "rinn" in q:
            conditions = []
            if "overdue" in q:
                conditions.append(
                    FilterCondition(
                        field="loan_status",
                        operator=ComparisonOperator.EQ,
                        value="overdue",
                    )
                )
            elif "defaulted" in q:
                conditions.append(
                    FilterCondition(
                        field="loan_status",
                        operator=ComparisonOperator.EQ,
                        value="defaulted",
                    )
                )
            elif "active" in q:
                conditions.append(
                    FilterCondition(
                        field="loan_status",
                        operator=ComparisonOperator.EQ,
                        value="active",
                    )
                )

            # Repayment / installment filters
            match_inst = re.search(
                r"(?:installment|payment)\s*(?:greater than|>|above)\s*(\d+)", q
            )
            if match_inst:
                conditions.append(
                    FilterCondition(
                        field="monthly_installment",
                        operator=ComparisonOperator.GT,
                        value=float(match_inst.group(1)),
                    )
                )

            return PredicateExpression(table="loans", conditions=conditions)

        # 2. Customers Table Queries
        if (
            "customer" in q
            or "client" in q
            or "people" in q
            or "who is" in q
            or "tell me about" in q
            or "information" in q
        ):
            conditions = []
            if "nepal" in q:
                conditions.append(
                    FilterCondition(
                        field="address_country",
                        operator=ComparisonOperator.EQ,
                        value="Nepal",
                    )
                )
            elif "nigeria" in q or "james" in q:
                conditions.append(
                    FilterCondition(
                        field="address_country",
                        operator=ComparisonOperator.EQ,
                        value="Nigeria",
                    )
                )
            elif "usa" in q or "america" in q or "emily" in q:
                conditions.append(
                    FilterCondition(
                        field="address_country",
                        operator=ComparisonOperator.EQ,
                        value="USA",
                    )
                )

            # Specific names
            for name in [
                "aarav",
                "priya",
                "rohan",
                "sita",
                "niranjan",
                "sunita",
                "dipak",
                "kamala",
                "james",
                "emily",
            ]:
                if name in q:
                    capitalized = name.capitalize()
                    if name == "aarav" or name == "sharma":
                        capitalized = "Aarav Sharma"
                    elif name == "priya":
                        capitalized = "Priya Sharma"
                    elif name == "rohan":
                        capitalized = "Rohan Adhikari"
                    elif name == "sita":
                        capitalized = "Sita Thapa"
                    elif name == "niranjan":
                        capitalized = "Niranjan Shrestha"
                    elif name == "sunita":
                        capitalized = "Sunita Rai"
                    elif name == "dipak":
                        capitalized = "Dipak Gurung"
                    elif name == "kamala":
                        capitalized = "Kamala Tamang"
                    elif name == "james":
                        capitalized = "James Okonkwo"
                    elif name == "emily":
                        capitalized = "Emily Chen"
                    conditions.append(
                        FilterCondition(
                            field="full_name",
                            operator=ComparisonOperator.EQ,
                            value=capitalized,
                        )
                    )
                    break

            return PredicateExpression(table="customers", conditions=conditions)

        # 3. Accounts Table Queries
        if "account" in q or "balance" in q or "khata" in q or "dhan" in q:
            conditions = []

            # Account type
            if "checking" in q:
                conditions.append(
                    FilterCondition(
                        field="account_type",
                        operator=ComparisonOperator.EQ,
                        value="checking",
                    )
                )
            elif "savings" in q or "bachat" in q:
                conditions.append(
                    FilterCondition(
                        field="account_type",
                        operator=ComparisonOperator.EQ,
                        value="savings",
                    )
                )
            elif "fixed deposit" in q:
                conditions.append(
                    FilterCondition(
                        field="account_type",
                        operator=ComparisonOperator.EQ,
                        value="fixed_deposit",
                    )
                )

            # Balance amount filters
            match_bal_gt = re.search(
                r"(?:balance|dhan)\s*(?:greater than|more than|>|above)\s*(\d+)", q
            )
            if match_bal_gt:
                conditions.append(
                    FilterCondition(
                        field="current_balance",
                        operator=ComparisonOperator.GT,
                        value=float(match_bal_gt.group(1)),
                    )
                )
            match_bal_lt = re.search(
                r"(?:balance|dhan)\s*(?:less than|below|<)\s*(\d+)", q
            )
            if match_bal_lt:
                conditions.append(
                    FilterCondition(
                        field="current_balance",
                        operator=ComparisonOperator.LT,
                        value=float(match_bal_lt.group(1)),
                    )
                )

            # Customer name in account query (belongs_to_customer)
            names_map = {
                "aarav": "Aarav Sharma",
                "priya": "Priya Sharma",
                "rohan": "Rohan Adhikari",
                "sita": "Sita Thapa",
                "niranjan": "Niranjan Shrestha",
                "sunita": "Sunita Rai",
                "dipak": "Dipak Gurung",
                "kamala": "Kamala Tamang",
                "james": "James Okonkwo",
                "emily": "Emily Chen",
            }
            for name, full_name in names_map.items():
                if name in q:
                    conditions.append(
                        FilterCondition(
                            field="belongs_to_customer",
                            operator=ComparisonOperator.EQ,
                            value=full_name,
                        )
                    )
                    break

            return PredicateExpression(table="accounts", conditions=conditions)

        # 4. Interest Rates / General Rules
        if "rate" in q or "interest" in q or "byaj" in q:
            return PredicateExpression(
                table="entities",
                conditions=[
                    FilterCondition(
                        field="entity_type",
                        operator=ComparisonOperator.EQ,
                        value="interest_rate",
                    )
                ],
            )

        # General fallback to conversational chat if not matching typical DB tables
        return None

    async def generate_response(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> str:
        q = question.lower()
        if not result.rows:
            return "I could not find any matching banking data in the database."

        if predicate.table == "customers":
            if "nepal" in q:
                names = [row.get("full_name") for row in result.rows]
                return (
                    f"We have {result.row_count} customers from Nepal: "
                    + ", ".join(filter(None, names))
                    + "."
                )

            # Single customer details
            row = result.rows[0]
            details = [
                f"Name: {row.get('full_name')}",
                f"Occupation: {row.get('occupation')}",
                f"Email: {row.get('email')}",
                f"Country: {row.get('address_country')}",
                f"City: {row.get('address_city')}",
                f"Branch: {row.get('belongs_to_branch')}",
                f"KYC Status: {row.get('kyc_status')}",
            ]
            return f"Customer Profile for {row.get('full_name')}:\n" + "\n".join(
                details
            )

        elif predicate.table == "loans":
            lines = []
            for r in result.rows:
                lines.append(
                    f"Loan {r.get('loan_reference')} ({r.get('loan_type')}): Outstanding Balance: {r.get('currency', 'NPR')} {r.get('outstanding_balance')}, Status: {r.get('loan_status')}."
                )
            if "overdue" in q:
                return "The following customers have overdue loans:\n" + "\n".join(
                    lines
                )
            return "Loan Details:\n" + "\n".join(lines)

        elif predicate.table == "accounts":
            lines = []
            for r in result.rows:
                lines.append(
                    f"Account {r.get('account_number')} ({r.get('account_type')}): Balance: {r.get('currency', 'NPR')} {r.get('current_balance')} (Owner: {r.get('belongs_to_customer')})."
                )
            return "Account Details:\n" + "\n".join(lines)

        elif predicate.table == "entities":
            # Interest rates
            lines = []
            for r in result.rows:
                lines.append(
                    f"Product: {r.get('applies_to')}, Rate: {r.get('rate_value')}% ({r.get('rate_type')})."
                )
            return "NovBank Interest Rates:\n" + "\n".join(lines)

        return "Here is the requested information."

    async def generate_response_stream(
        self,
        question: str,
        predicate: PredicateExpression,
        result: QueryResult,
    ) -> AsyncIterator[str]:
        response = await self.generate_response(question, predicate, result)
        for word in response.split(" "):
            yield word + " "

    async def chat(self, question: str) -> str:
        q = question.lower()
        if any(g in q for g in ["hello", "hi", "hey"]):
            return "Hello! I am NovBank's logic assistant. I can query accounts, customers, loans, and interest rates. How can I help you today?"
        return "I am NovBank's logic-based support chatbot. I can retrieve account balances, customer KYC files, active/overdue loans, and current interest rates from the database. Please let me know how I can assist you."

    async def chat_stream(self, question: str) -> AsyncIterator[str]:
        response = await self.chat(question)
        for word in response.split(" "):
            yield word + " "
