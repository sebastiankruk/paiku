<!--
Copyright (C) 2026 Sebastian Ryszard Kruk (dev@kruk.me)

This file is part of the paiku project.

paiku is free software: you can redistribute it and/or modify
it under the terms of the GNU Affero General Public License as published
by the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

paiku is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU Affero General Public License for more details.

You should have received a copy of the GNU Affero General Public License
along with paiku. If not, see <https://www.gnu.org/licenses/>.
-->

<!--
Three sections, and they are in this order because that is the order a reviewer reads them in.

  What   what changed, and why, in prose
  Why    the reasoning, including what you rejected
  How    how it was checked -- the command, and what passing means

"How" is the section contributors most often omit, and it is the one that decides whether a
review takes two minutes or two days. "I ran the tests" is not an answer when there is no test
suite; `python scripts/check_config.py` and "against a PostgreSQL 16 container" is.

Delete any section that does not apply. Keep the headings' order if you keep them.
-->

## What

<!-- One or two sentences. What is different after this merges? -->

## Why

<!--
The reasoning, not the history of your thinking. What were the alternatives, and why is this
one better?

If this reverses a decision recorded elsewhere -- a comment, a document, a previous change --
say so here and say what was wrong with it. Reversing a decision silently is how the same
mistake gets made twice.
-->

## How it was checked

<!--
Every check you ran, and what its passing result means. Be specific:

    python3 scripts/check_license.py
    python3 scripts/check_third_party.py
    python3 scripts/check_config.py
    python3 scripts/check_docs.py
    python3 scripts/check_badges.py

If it needed a real PostgreSQL, say so and give the version, because "it works" against a
stub proves less than it sounds. If it needed a browser or a screenshot, say that too.

If something is NOT checked, say so. An unchecked change is fine; an unchecked change
described as checked is not.
-->

## Checklist

- [ ] `python3 scripts/check_license.py` passes
- [ ] `python3 scripts/check_third_party.py` passes, if `app/static/` was touched
- [ ] `python3 scripts/check_config.py` passes
- [ ] `python3 scripts/check_docs.py` passes
- [ ] No credential, cookie, `.env` content or personal energy data in the diff
- [ ] New source files carry the AGPL header (`scripts/check_license.py` fails without it)
- [ ] Documentation changed alongside the behaviour it describes
- [ ] Anything not verified above is named above
