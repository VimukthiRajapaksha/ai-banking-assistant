#!/bin/sh
# Seeds the consent model -- elements and purposes -- into Asgardeo's Consent
# Management API v2 and prints the purpose IDs the MCP server needs.
#
# Idempotent: every element and purpose is looked up by name before it is
# created, so a re-run reuses what exists. That matters more here than it would
# elsewhere: Asgardeo refuses to delete an element or purpose once a consent
# references it (409), so a duplicate created by a careless re-run is permanent.
#
# Purpose IDs cannot be pinned -- Asgardeo mints them on create -- which is why
# they are printed for the MCP server rather than committed.
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
[ -f "$HERE/.env" ] && . "$HERE/.env"

: "${ASGARDEO__BASE_URL:?set ASGARDEO__BASE_URL in .env (https://api.asgardeo.io/t/<org>)}"
: "${ASGARDEO__CLIENT_ID:?set ASGARDEO__CLIENT_ID in .env}"
: "${ASGARDEO__CLIENT_SECRET:?set ASGARDEO__CLIENT_SECRET in .env}"

API="${ASGARDEO__BASE_URL%/}/api/identity/consent-mgt/v2.0"
ACCOUNT_PURPOSE=account_information_access
PAYMENT_PURPOSE=payment_initiation

say() { printf '==> %s\n' "$*"; }
die() { printf '!! %s\n' "$*" >&2; exit 1; }

say "requesting a token from ${ASGARDEO__BASE_URL}"
TOKEN="$(curl -s -u "${ASGARDEO__CLIENT_ID}:${ASGARDEO__CLIENT_SECRET}" \
	-d grant_type=client_credentials \
	--data-urlencode "scope=internal_consent_mgt_element_view internal_consent_mgt_element_create internal_consent_mgt_purpose_view internal_consent_mgt_purpose_create" \
	"${ASGARDEO__BASE_URL%/}/oauth2/token" | jq -r '.access_token // empty')"
[ -n "$TOKEN" ] || die "could not obtain a token -- check the client id, secret and its API authorization"

# api METHOD PATH [BODY] -> prints the response body; fails on a non-2xx.
api() {
	out="$(mktemp)"
	code="$(curl -s -o "$out" -w '%{http_code}' -X "$1" "$API$2" \
		-H "Authorization: Bearer $TOKEN" -H 'Accept: application/json' \
		${3:+-H 'Content-Type: application/json' -d "$3"})"
	case "$code" in
	2*) cat "$out"; rm -f "$out" ;;
	*) printf '!! %s %s -> %s: %s\n' "$1" "$2" "$code" "$(cat "$out")" >&2; rm -f "$out"; return 1 ;;
	esac
}

# find KIND NAME -> prints the id of the element/purpose with exactly that
# name, or nothing. `filter=name eq` is exact, but the listing key differs per
# kind (Elements / Purposes), hence the jq over both.
find_id() {
	api GET "/$1?limit=100&filter=$(printf 'name eq %s' "$2" | jq -sRr @uri)" |
		jq -r --arg n "$2" '[(.Elements // .Purposes // [])[] | select(.name == $n)] | .[0].id // empty'
}

# element NAME DISPLAY DESCRIPTION CATEGORY -> prints the element's id.
element() {
	id="$(find_id elements "$1")"
	if [ -n "$id" ]; then
		printf '%s' "$id"
		return
	fi
	api POST /elements "$(jq -nc --arg n "$1" --arg d "$2" --arg desc "$3" --arg c "$4" \
		'{name: $n, displayName: $d, description: $desc, properties: {category: $c}}')" | jq -r '.id'
}

say "elements"
ACCOUNTS="$(element ReadAccountsDetail 'Account details' 'Names, numbers and types of your accounts' account)"
BALANCES="$(element ReadBalances 'Balances' 'Current and available balances' account)"
TRANSACTIONS="$(element ReadTransactionsDetail 'Transaction history' 'Amounts, dates and descriptions of your transactions' transaction)"
PAYMENT="$(element InitiatePayment 'Make a payment' 'Send one payment from your account' payment)"

# purpose NAME BODY -> prints the purpose's id, creating it only if missing.
purpose() {
	id="$(find_id purposes "$1")"
	if [ -n "$id" ]; then
		say "reusing purpose $1 ($id)" >&2
		printf '%s' "$id"
		return
	fi
	say "creating purpose $1" >&2
	api POST /purposes "$2" | jq -r '.id'
}

# Accounts and balances are mandatory: every account-information tool needs
# them, transitively (see tools/catalog.py). Transaction history is the one
# permission a consent may or may not carry.
ACCOUNT_ID="$(purpose "$ACCOUNT_PURPOSE" "$(jq -nc --arg n "$ACCOUNT_PURPOSE" \
	--arg a "$ACCOUNTS" --arg b "$BALANCES" --arg t "$TRANSACTIONS" '{
	name: $n, type: "AccountInformation", version: "v1",
	description: "Let an AI assistant read your account information on your behalf",
	elements: [{id: $a, mandatory: true}, {id: $b, mandatory: true}, {id: $t, mandatory: false}],
	properties: {displayName: "Account information", recurring: "true", maxValiditySeconds: "3600"}}')")"

PAYMENT_ID="$(purpose "$PAYMENT_PURPOSE" "$(jq -nc --arg n "$PAYMENT_PURPOSE" --arg p "$PAYMENT" '{
	name: $n, type: "PaymentInitiation", version: "v1",
	description: "Let an AI assistant make one payment that you approve",
	elements: [{id: $p, mandatory: true}],
	properties: {displayName: "Payment", singleUse: "true", maxValiditySeconds: "600"}}')")"

[ -n "$ACCOUNT_ID" ] && [ -n "$PAYMENT_ID" ] || die "could not resolve both purpose ids"

cat <<EOF

==> consent model seeded. Purpose IDs for the MCP server:
MCP_CONSENT__ACCOUNT_ACCESS_PURPOSE_ID=$ACCOUNT_ID
MCP_CONSENT__ACCOUNT_ACCESS_PURPOSE_NAME=$ACCOUNT_PURPOSE
MCP_CONSENT__PAYMENT_PURPOSE_ID=$PAYMENT_ID
MCP_CONSENT__PAYMENT_PURPOSE_NAME=$PAYMENT_PURPOSE
EOF
