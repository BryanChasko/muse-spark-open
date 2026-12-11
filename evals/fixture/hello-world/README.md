# fixture: hello-world

the smallest task that proves the endpoint, the harness, and the ledger
agree. the runner sends exactly the prompt in `prompt.md` with `max_tokens`
64 and records the reply, the usage, and the ledger rows. it passes when
the reply, stripped and lowercased, equals the `exact` string in
`reference.json`.

this fixture also carries the base-fail check: the same prompt with no
system instruction and no context must not pass by accident. a fixture the
base run passes proves nothing, so the qualification gate rejects it.
