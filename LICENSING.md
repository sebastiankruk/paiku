# Licensing

paiku is licensed under the **GNU Affero General Public License, version 3 or (at your
option) any later version**. The SPDX expression is `AGPL-3.0-or-later`, and it appears in
`pyproject.toml`, `package.json` and this file. `scripts/check_license.py` fails if those
disagree, so there is one licence statement rather than four.

The full text is in [`LICENSE`](LICENSE). This file is not a substitute for it and does not
summarise it — it explains why this licence, and what it asks of you.

## Who holds the copyright

**Sebastian Ryszard Kruk** (`dev@kruk.me`), the author of paiku.

That is the answer to "who owns this", stated once here. It appears in exactly two other
places, and both exist because something else needs it: the copyright header on every
first-party source file, and the `authors` table in `pyproject.toml` /
`package.json`.

`LICENSE` does **not** name anyone, and must not. It is the FSF's text, verbatim — the last
section of it is the FSF's own instructions for applying the licence, which tell you to put
the copyright line and `<year> <name of author>` in your *source files* rather than in the
licence. That is what the headers are for. `scripts/check_license.py` fails if `LICENSE`
differs from the verbatim text, so adding a name to it would break the one check that
guarantees nobody quietly edited the licence.

There is no company behind paiku and no CLA. The holder is a person; a patch author keeps
their own claim and adds a line beside the existing one rather than replacing it.

## Why AGPL rather than GPL

GPL makes a condition of *distribution*: if you ship the software to someone, you owe them
the source. AGPL adds conveyance over a **network**. If you run a modified version and
someone else interacts with it — through a browser, an API call, anything — section 13
requires you to offer those users the corresponding source of your modified version.

That is the whole difference, and it is the difference that matters for this project. paiku
is a web application. Under GPL alone, a household could install it, improve it substantially,
and run the result for their neighbours without publishing anything, because nothing was
distributed. Under AGPL that is the case the licence was written for.

The alternative was not nothing. The MIT and BSD licences would be simpler and would let
anybody do anything, including offering paiku as a hosted service with no obligation to
share changes. That is a legitimate choice for a library. For software whose value is that
it keeps working for the people who run it — and that a company cannot absorb into a paid
product and close — AGPL is the licence that expresses the intent.

### Who is expected to do what

| You are | Your obligation |
| --- | --- |
| Running it for yourself | Nothing. No obligation to publish anything. |
| Modifying it and running it for yourself | Nothing. Keep your changes private. |
| Running a modified version where others interact with it | Offer those users your source. Section 13. |
| Distributing it, modified or not | Convey the licence, keep the notices, offer source. Sections 4, 5, 6. |
| Selling it, or charging for support | Same as distributing. The price is not the trigger; conveyance is. |

A paid deployment is not a licence violation. Charging for hosting, for installation, or for
support does not change the obligation, which is to offer source — not to refrain from
charging.

## Why "or later"

`AGPL-3.0-or-later` means a recipient may distribute paiku under AGPL-3.0 or under any
later version the Free Software Foundation publishes. `AGPL-3.0-only` would pin every
recipient to this exact text forever.

The practical reasons: paiku has historically been self-hosted with no published grants, so
there is no existing recipient holding a licence whose terms would need to be honoured. And
`or later` leaves room for a future AGPL revision to fix problems in this one — which
section 14 explicitly contemplates — without stranding anyone who received this version.

The cost is that you cannot require recipients to use AGPL-3.0 specifically. That is the
standard trade for every `-or later` licence, and for copyleft it is a small one: later
versions of the AGPL have not weakened it.

## What section 13 actually obliges

If you run a modified version and others interact with it remotely, you must **prominently
offer** those users the Corresponding Source of your modified version. In practice, for
paiku:

1. **Offer, not publish.** A link to a source archive, a `git clone` URL, or an email
   address that yields it is enough. You do not need to push your modifications to a public
   repository.
2. **"All users interacting with it."** Not just people who ask. The offer has to be visible
   to the users of the running instance — which is why the footer notice links to the source
   rather than merely mentioning that a licence exists.
3. **Your modifications.** The corresponding source of *your* version. The paiku source is in
   the repository already; what you owe is what you changed.
4. **Under section 6 of the licence,** the offer may be satisfied by conveying the source
   through a network server, which is what a `git clone` URL does.

`public_url` and the footer's source link exist for this. The section 13 surface has to be
visible on the running application, not only in a repository file, because the obligation is
triggered by the running instance.

## What a patch must carry

A pull request patch keeps the repository's licence. There is no CLA in this project, and
none is required: contributing to an AGPL project means contributing under AGPL-3.0-or-later,
and the header on every source file is what records that.

Practically: keep the existing copyright header intact. If you add a new file, copy the
header from a neighbouring one — `scripts/check_license.py` fails a source file without it.
You may add your own copyright line alongside the existing one; you may not remove the
project's.

You do not need to sign anything, and there is no Developer Certificate of Origin in this
project. If you want your patch to carry your own name in the history, the commit author
field is the mechanism, and it is yours to set.

## Corresponding source

The source for paiku is the repository:

    https://github.com/sebastiankruk/paiku

The development history, including everything before the public repository began, is at:

    https://github.com/sebastiankruk/paiku-arch   (private)

The public repository starts from a single commit because the earlier history contained
credentials that could not be removed without a rewrite, and a published repository cannot
un-publish a commit. The tree is identical; only the history is shorter.

If you are running a modified version, you owe your users the source of **your** version.
Point the footer's source setting at wherever that lives.

## What this does not cover

This file describes the licence. It makes no claim about the accuracy of paiku's tariff
calculations, its energy-cost estimates, or its savings figures. Those are the operator's
responsibility and depend on data the software does not control — see
[`docs/ROADMAP.md`](docs/ROADMAP.md) for the changes planned against the cost and savings
engine. A licence is not a warranty of correctness, and section 15 of the licence says so
explicitly.

## Checking it

```sh
python scripts/check_license.py
```

It verifies that `LICENSE` is the complete verbatim text including section 5(d) and section
13, that all four declarations agree on `AGPL-3.0-or-later`, and that every first-party
source file carries the notice.

The twelve vendored bundles under `app/static/` are excluded by name, not by directory, and the
list is imported from `check_third_party.py` rather than restated here. A directory-wide
exemption is a blank cheque for anything added to it later. The other seven files in
`app/static/` are paiku's own — they are there because that is where a browser looks — and they
carry the header like everything else.

Their licences are not checked by that script, because they are a different obligation:

```sh
python scripts/check_third_party.py
```

That one asserts each vendored file still carries **its own** copyright and permission notice.
MIT requires it in all copies, and nothing else in this project would notice its loss.
[`app/static/THIRD-PARTY.md`](app/static/THIRD-PARTY.md) is the inventory it reads.

None of this is about compatibility. MIT, BSD and Apache-2.0 are one-way compatible with
AGPL-3.0, so every one of those bundles may be combined with paiku and the result distributed
under AGPL-3.0. The obligation is attribution, and attribution is what a stripped banner
removes.
