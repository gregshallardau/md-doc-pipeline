---
title: Golden Form
pdf_forms: true
---
# Golden Form

## Applicant

**Full name** ?[text: full_name, required]

**Plan** ?[select: plan | Basic | Standard | Premium]

**Contact by** ?[radio-inline: contact | Email | Phone]

?[checkbox: agree, label=I agree to the terms]

**Existing customer?** ?[yesno: existing]

**Signature** ?[signature: signature]

## Address

?[box: widths=72,28]
**Street** ?[text: street] | **Unit** ?[text: unit]
**City** ?[text: city] | **Postcode** ?[text: postcode]
**Email** ?[email: email] | **Start date** ?[date: start_date]
?[/box]

?[row]
**Notes** ?[textarea: notes, rows=3]
?[/row]

| Field | Value |
|---|---|
| Reference | ?[text: reference] |
