Fixture workspace for tests/test_refactor_workspace.py (issue #99).

Synthetic documents for three fictional clients (clients/*) and two policies
(policies/*). Each shared passage exercises one way `md-doc refactor` used to
miss duplicates:

- contracts: the same clauses with different client names (a config key, client_name)
  and different payment terms (a value passed with {% with %})
- proposals, "Our approach": one copy has an extra sentence at the end
- proposals, "Deliverables": `-`, `*` and `+` bullets, `**` and `__` emphasis, soft wraps
- proposals, "Why Blueshift": one copy has an inserted paragraph
- northwind proposal and policies/privacy.md: the same section in sibling folders
- every document has `author: Blueshift Consulting`; client documents mostly `status: draft`
- policies: an incident paragraph under headings of different levels, a contact
  paragraph with curly vs straight quotes (reported, never applied), and a
  paragraph that only shares a phrase (must not match)
