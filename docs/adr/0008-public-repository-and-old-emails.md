# 0008 The repository stays public and old emails stay in the history

Español: [0008-public-repository-and-old-emails.es.md](0008-public-repository-and-old-emails.es.md)

* Status: accepted
* Date: 2026-12-17

## Context

* The repository is public, see [ADR 0003](0003-real-projects-out-of-the-repository.md)
* Some old commits use a personal email instead of the GitHub no reply address, so those emails can be seen, see issue #91
* Making the repository private was considered, see issue #167

## Options

* Rewrite the history: it changes every hash and does not erase what someone may already have copied
* Publish a new repository without history: the links to issues and pull requests are lost
* Make the repository private: the free plan would likely drop branch protection and the security scans
* Accept that those emails are visible

## Decision

* The repository stays public
* The old emails stay in the history, and it is not rewritten
* New commits use the GitHub no reply address

## Consequences

* Anyone can read the emails in the old commits
* Each collaborator sets the no reply address in Git and can turn on the GitHub option that blocks pushes that expose the email
* We would revisit this if an author of those commits asks for their email to be removed
