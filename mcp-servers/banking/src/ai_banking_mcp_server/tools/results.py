"""What each tool returns, as strict models.

The SDK derives every tool's `outputSchema` from these, so a client is told
exactly which fields come back, and a result that drifts from its schema fails
here rather than reaching the model.

Fields are chosen for the model that reads them, not copied from the bank.
A bank row is built for the bank's other callers: it carries identifiers no
tool takes, and on a transaction it repeats the account on every row. Each of
those costs tokens on every call and is one more thing the model can quote
back to a customer. So a field is here only if some tool takes it as input, or
it answers something a customer asks. Field names stay in the bank's
camelCase: the gateway's masking guardrail matches `accountNumber` by name.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class _Result(BaseModel):
    # Closed, so the published schema says `additionalProperties: false` and an
    # unexpected field is a bug here rather than a silent leak to the model.
    model_config = ConfigDict(extra="forbid")


class Account(_Result):
    id: str = Field(description="The account's identifier; get_transactions takes it as `account_id`.")
    accountNumber: str = Field(description="The number the customer knows the account by.")
    name: str
    type: str = Field(description="For example CURRENT or SAVINGS.")
    currency: str = Field(description="ISO 4217 code.")
    balance: float = Field(description="The current balance, in `currency`.")


class Accounts(_Result):
    accounts: list[Account]


class Transaction(_Result):
    date: str = Field(description="YYYY-MM-DD.")
    account: str = Field(description="The name of the account the transaction is on.")
    description: str = Field(description="The merchant or counterparty.")
    category: str
    amount: float = Field(description="Negative for money out, positive for money in.")
    currency: str = Field(description="ISO 4217 code.")


class Transactions(_Result):
    transactions: list[Transaction] = Field(description="Newest first.")
    total: int = Field(description="How many transactions match in all, across every page.")
    nextOffset: int | None = Field(
        description="The `offset` that returns the next page, or null when this is the last page."
    )


class Payee(_Result):
    name: str = Field(description="The name to use when paying them.")
    type: str = Field(description="For example friend, utility or landlord.")
    bank: str
    currency: str = Field(description="ISO 4217 code.")
    lastPaidOn: str = Field(description="YYYY-MM-DD.")


class Payees(_Result):
    payees: list[Payee] = Field(description="Most recently paid first.")


class TermMonths(_Result):
    min: int
    max: int


class Product(_Result):
    name: str
    type: str = Field(description="LOAN, MORTGAGE or SAVINGS.")
    description: str
    interestRate: float = Field(description="Annual rate, in percent: 5.9 means 5.9% a year.")
    rateType: str = Field(description="FIXED or VARIABLE.")
    minAmount: float | None = Field(description="The smallest amount accepted, or null for no minimum.")
    maxAmount: float | None = Field(description="The largest amount accepted, or null for no limit.")
    termMonths: TermMonths | None = Field(description="The range of terms offered, or null if there is no term.")
    currency: str = Field(description="ISO 4217 code.")


class Products(_Result):
    products: list[Product]


class Payment(_Result):
    paymentId: str = Field(description="The bank's reference for this payment, for the customer's records.")
    status: str = Field(description="EXECUTED once the money has moved.")
    payee: str
    amount: str
    reference: str | None = Field(description="What the payment is for, as the customer gave it.")
    paidFrom: str = Field(description="The name of the account the money was taken from.")
    balanceAfter: float = Field(description="That account's balance after the payment.")
    currency: str = Field(description="ISO 4217 code.")
    executedAt: str = Field(description="When the payment was made, as an ISO 8601 timestamp.")
