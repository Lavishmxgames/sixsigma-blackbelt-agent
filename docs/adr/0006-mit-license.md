# 0006 MIT license

Español: [0006-mit-license.es.md](0006-mit-license.es.md)

* Status: accepted
* Date: 2026-12-10

## Context

* The repository is public and `LICENSE` said "All rights reserved", so nobody had permission to use, copy or improve it
* The project is personal, not owned by a company, and the Green Belt who collaborates was told and agrees
* The code is Python scripts, plus templates and documents, and no patents are involved
* The data of real company projects never enters the repository, see [ADR 0003](0003-real-projects-out-of-the-repository.md)

## Options

* Keep the proprietary license: full control, but nobody can use it or contribute with clear terms
* MIT: short, the most common in the Python ecosystem, easy for any Green Belt or company to accept
* Apache 2.0: adds a patent grant and an explicit contribution clause, but is longer and asks for more notices
* Read only, with no outside contributions: safe, but the repository would not help anyone else

## Decision

* The repository uses the MIT license, in `LICENSE`, with the copyright of Jesús Baeza
* On GitHub, a person who contributes accepts the license of the repository for that contribution
* The license covers the code and the documents, and never the data of a company project

## Consequences

* Anyone can use, copy, modify and distribute the project, keeping the copyright notice
* The owner still decides every merge, see [ADR 0005](0005-agents-merge-when-the-owner-asks.md)
* Versions published before this decision were seen under the proprietary license, and this does not change what someone already copied
* If a patent clause or a contribution agreement is needed later, this ADR is superseded
