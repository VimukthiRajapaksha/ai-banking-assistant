#!/bin/sh
# Writes a realistic set of consents for one customer, shaped exactly as the
# MCP server writes them, so the consent portal can be exercised before the MCP
# server moves from OpenFGC to Asgardeo.
#
# Run seed.sh first. Not idempotent by design: each run adds records, and
# Asgardeo has no consent delete. Asgardeo also keeps one live consent per
# (subject, service, purpose) -- a new one REVOKES the previous -- so a run ends
# with one active account-information consent, one pending payment, and the
# consents they replaced.
set -eu

HERE="$(cd "$(dirname "$0")" && pwd)"
# shellcheck disable=SC1091
[ -f "$HERE/.env" ] && . "$HERE/.env"

: "${ASGARDEO__BASE_URL:?set ASGARDEO__BASE_URL in .env}"
: "${ASGARDEO__CLIENT_ID:?set ASGARDEO__CLIENT_ID in .env}"
: "${ASGARDEO__CLIENT_SECRET:?set ASGARDEO__CLIENT_SECRET in .env}"

# The customer from platform/identity/thunderid/03-users-and-roles.yaml: its
# user id is the `sub` of every token it is issued.
SUBJECT="${SUBJECT:-246dc686-ee3a-5e2d-ba29-e60037395a28}"
SUBJECT_NAME="${SUBJECT_NAME:-Alex Morgan}"
SERVICE_ID="${SERVICE_ID:-apex-banking-agent}"

API="${ASGARDEO__BASE_URL%/}/api/identity/consent-mgt/v2.0"

say() { printf '==> %s\n' "$*"; }
die() { printf '!! %s\n' "$*" >&2; exit 1; }

TOKEN="$(curl -s -u "${ASGARDEO__CLIENT_ID}:${ASGARDEO__CLIENT_SECRET}" \
	-d grant_type=client_credentials \
	--data-urlencode "scope=internal_consent_mgt_purpose_view internal_consent_mgt_consent_view internal_consent_mgt_consent_create internal_consent_mgt_consent_update" \
	"${ASGARDEO__BASE_URL%/}/oauth2/token" | jq -r '.access_token // empty')"
[ -n "$TOKEN" ] || die "could not obtain a token"

api() {
	curl -sf -X "$1" "$API$2" -H "Authorization: Bearer $TOKEN" -H 'Accept: application/json' \
		${3:+-H 'Content-Type: application/json' -d "$3"} || die "$1 $2 failed"
}

# purpose NAME -> "<purpose id> <element ids by name as JSON>"
purpose() {
	id="$(api GET "/purposes?filter=$(printf 'name eq %s' "$1" | jq -sRr @uri)" | jq -r '.Purposes[0].id // empty')"
	[ -n "$id" ] || die "purpose $1 not found -- run seed.sh first"
	printf '%s' "$id"
}
element_id() { # PURPOSE_ID ELEMENT_NAME
	api GET "/purposes/$1" | jq -r --arg n "$2" '.elements[] | select(.name == $n) | .id'
}

ACCOUNT="$(purpose account_information_access)"
PAYMENT="$(purpose payment_initiation)"
E_ACCOUNTS="$(element_id "$ACCOUNT" ReadAccountsDetail)"
E_BALANCES="$(element_id "$ACCOUNT" ReadBalances)"
E_TRANSACTIONS="$(element_id "$ACCOUNT" ReadTransactionsDetail)"
E_PAYMENT="$(element_id "$PAYMENT" InitiatePayment)"

now_ms() { echo "$(($(date +%s) * 1000))"; }

# create PURPOSE_ID ELEMENT_IDS_JSON VALIDITY_SECONDS EXTRA_PROPERTIES_JSON -> id
create() {
	api POST /consents "$(jq -nc --arg s "$SUBJECT" --arg sn "$SUBJECT_NAME" --arg svc "$SERVICE_ID" \
		--arg p "$1" --argjson e "$2" --argjson exp "$(($(now_ms) + $3 * 1000))" --argjson extra "$4" '{
		subjectId: $s, serviceId: $svc, language: "en",
		purposes: [{id: $p, elements: [$e[] | {id: .}]}],
		expiryTime: $exp,
		authorizations: [{userId: $s, type: "USER"}],
		properties: ({
			subject: $s, subjectName: $sn,
			applicationId: "apex-portal-client", applicationName: "Apex Bank portal",
			agentId: $svc, agentName: "Apex Banking Assistant"
		} + $extra)}')" | jq -r '.id'
}

# decide ID STATE [EXTRA_PROPERTIES_JSON] -- the customer's answer. Properties
# are replaced wholesale by PATCH, so they are read and merged first.
decide() {
	extra="${3:-}"
	[ -n "$extra" ] || extra='{}'
	# decidedAt, as the portal writes it: the authorization's own timestamp is
	# overwritten by a later revoke.
	props="$(api GET "/consents/$1" | jq -c --argjson extra "$extra" --arg at "$(now_ms)" \
		'(.properties // {}) + $extra + {decidedAt: $at}')"
	api PATCH "/consents/$1" "$(jq -nc --arg u "$SUBJECT" --arg st "$2" --argjson p "$props" \
		'{authorizations: [{userId: $u, state: $st}], properties: $p}')" >/dev/null
}

say "account information: accounts and balances, approved, then replaced by a broader request"
first="$(create "$ACCOUNT" "[\"$E_ACCOUNTS\",\"$E_BALANCES\"]" 3600 '{"conversationId":"sample-1"}')"
decide "$first" APPROVED
second="$(create "$ACCOUNT" "[\"$E_ACCOUNTS\",\"$E_BALANCES\",\"$E_TRANSACTIONS\"]" 3600 '{"conversationId":"sample-2"}')"
decide "$second" APPROVED
say "  replaced: $first  active: $second"

say "payments: one approved and replaced, one pending"
paid="$(create "$PAYMENT" "[\"$E_PAYMENT\"]" 600 '{
	"payee":"Dana Smith","payeeAccountNumber":"0011223344","payeeBank":"Apex Bank",
	"amount":"12500.00","currency":"USD","reference":"Rent - November","stepUp":"passkey",
	"conversationId":"sample-3"}')"
decide "$paid" APPROVED '{"debtorAccountId":"acc-001","debtorAccountName":"Everyday Checking","debtorAccountNumber":"****4521"}'
pending="$(create "$PAYMENT" "[\"$E_PAYMENT\"]" 600 '{
	"payee":"Sam Lee","payeeAccountNumber":"5566778899","payeeBank":"Harbor Credit Union",
	"amount":"240.75","currency":"USD","reference":"Dinner split","stepUp":"passkey",
	"conversationId":"sample-4"}')"
say "  replaced: $paid  pending: $pending"

say "done -- consents for subject $SUBJECT"
