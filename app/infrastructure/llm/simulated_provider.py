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


CUSTOMER_NAMES_MAP: dict[str, str] = {
    "aarav": "Aarav Sharma",
    "sharma": "Aarav Sharma",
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

LOAN_STATUS_MAP: dict[str, str] = {
    "overdue": "overdue",
    "defaulted": "defaulted",
    "active": "active",
}

ACCOUNT_TYPE_MAP: dict[str, str] = {
    "checking": "checking",
    "savings": "savings",
    "bachat": "savings",
    "fixed deposit": "fixed_deposit",
}

COUNTRY_MAP: dict[str, str] = {
    "nepal": "Nepal",
    "nigeria": "Nigeria",
    "usa": "USA",
    "america": "USA",
}


class SimulatedProvider(LLMProvider):
    """
    A simulated, rule-based LLM provider for development/offline fallback.
    Parses natural language questions into valid PredicateExpressions using keyword patterns,
    and constructs human-friendly responses from DB query results.
    """

    async def generate_predicate(
        self, question: str, schema: str
    ) -> PredicateExpression | None:
        """Parse natural language banking questions into PredicateExpression objects."""
        q = question.lower().strip()
        if self._is_out_of_scope(q):
            return None

        for parser in (
            self._parse_loans,
            self._parse_customers,
            self._parse_accounts,
            self._parse_interest_rates,
        ):
            pred = parser(q)
            if pred is not None:
                return pred

        return None

    def _is_out_of_scope(self, q: str) -> bool:
        """Check if the user input is greeting or out-of-scope non-banking question."""
        greetings = (
            "hello",
            "hi ",
            "hey",
            "who are you",
            "help",
            "good morning",
            "good afternoon",
        )
        if any(greet in q for greet in greetings):
            return True
        oos_patterns = ("capital of", "weather", "translate", "convert temp")
        return any(oos in q for oos in oos_patterns)

    def _parse_loans(self, q: str) -> PredicateExpression | None:
        """Extract loan filter predicates."""
        if not ("loan" in q or "rinn" in q):
            return None

        conditions: list[FilterCondition] = []
        for keyword, status in LOAN_STATUS_MAP.items():
            if keyword in q:
                conditions.append(
                    FilterCondition(
                        field="loan_status",
                        operator=ComparisonOperator.EQ,
                        value=status,
                    )
                )
                break

        match_inst = re.search(r"(?:installment|payment)\s*(?:greater than|>|above)\s*(\d+)", q)
        if match_inst:
            conditions.append(
                FilterCondition(
                    field="monthly_installment",
                    operator=ComparisonOperator.GT,
                    value=float(match_inst.group(1)),
                )
            )

        return PredicateExpression(table="loans", conditions=conditions)

    def _parse_customers(self, q: str) -> PredicateExpression | None:
        """Extract customer filter predicates."""
        triggers = ("customer", "client", "people", "who is", "tell me about", "information")
        if not any(t in q for t in triggers):
            return None

        conditions: list[FilterCondition] = []
        for keyword, country in COUNTRY_MAP.items():
            if keyword in q:
                conditions.append(
                    FilterCondition(
                        field="address_country",
                        operator=ComparisonOperator.EQ,
                        value=country,
                    )
                )
                break

        for name, full_name in CUSTOMER_NAMES_MAP.items():
            if name in q:
                conditions.append(
                    FilterCondition(
                        field="full_name",
                        operator=ComparisonOperator.EQ,
                        value=full_name,
                    )
                )
                break

        return PredicateExpression(table="customers", conditions=conditions)

    def _parse_accounts(self, q: str) -> PredicateExpression | None:
        """Extract account filter predicates."""
        triggers = ("account", "balance", "khata", "dhan")
        if not any(t in q for t in triggers):
            return None

        conditions: list[FilterCondition] = []
        for keyword, acc_type in ACCOUNT_TYPE_MAP.items():
            if keyword in q:
                conditions.append(
                    FilterCondition(
                        field="account_type",
                        operator=ComparisonOperator.EQ,
                        value=acc_type,
                    )
                )
                break

        match_bal_gt = re.search(r"(?:balance|dhan)\s*(?:greater than|more than|>|above)\s*(\d+)", q)
        if match_bal_gt:
            conditions.append(
                FilterCondition(
                    field="current_balance",
                    operator=ComparisonOperator.GT,
                    value=float(match_bal_gt.group(1)),
                )
            )

        match_bal_lt = re.search(r"(?:balance|dhan)\s*(?:less than|below|<)\s*(\d+)", q)
        if match_bal_lt:
            conditions.append(
                FilterCondition(
                    field="current_balance",
                    operator=ComparisonOperator.LT,
                    value=float(match_bal_lt.group(1)),
                )
            )

        for name, full_name in CUSTOMER_NAMES_MAP.items():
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

    def _parse_interest_rates(self, q: str) -> PredicateExpression | None:
        """Extract interest rate query predicates."""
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
        return None

    def _format_customer_response(self, q: str, result: QueryResult) -> str:
        """Format customer query results."""
        if "nepal" in q:
            names = [row.get("full_name") for row in result.rows]
            return f"We have {result.row_count} customers from Nepal: {', '.join(filter(None, names))}."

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
        return f"Customer Profile for {row.get('full_name')}:\n" + "\n".join(details)

    def _format_loan_response(self, q: str, result: QueryResult) -> str:
        """Format loan query results."""
        lines = [
            f"Loan {r.get('loan_reference')} ({r.get('loan_type')}): "
            f"Outstanding Balance: {r.get('currency', 'NPR')} {r.get('outstanding_balance')}, "
            f"Status: {r.get('loan_status')}."
            for r in result.rows
        ]
        header = "The following customers have overdue loans:\n" if "overdue" in q else "Loan Details:\n"
        return header + "\n".join(lines)

    def _format_account_response(self, result: QueryResult) -> str:
        """Format account query results."""
        lines = [
            f"Account {r.get('account_number')} ({r.get('account_type')}): "
            f"Balance: {r.get('currency', 'NPR')} {r.get('current_balance')} "
            f"(Owner: {r.get('belongs_to_customer')})."
            for r in result.rows
        ]
        return "Account Details:\n" + "\n".join(lines)

    def _format_entity_response(self, result: QueryResult) -> str:
        """Format entity (interest rate) query results."""
        lines = [
            f"Product: {r.get('applies_to')}, Rate: {r.get('rate_value')}% ({r.get('rate_type')})."
            for r in result.rows
        ]
        return "NovBank Interest Rates:\n" + "\n".join(lines)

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
            return self._format_customer_response(q, result)
        if predicate.table == "loans":
            return self._format_loan_response(q, result)
        if predicate.table == "accounts":
            return self._format_account_response(result)
        if predicate.table == "entities":
            return self._format_entity_response(result)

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
