---
title: "NASA OSDR"
description: "How nasa-mcp searches NASA's Open Science Data Repository (GeneLab, space biology): studies, ISA metadata, data files and citation."
type: Reference
tags:
  - osdr
  - genelab
  - space-biology
  - service
generated:
  by: "claude/opus-5.5"
  at: "2026-11-27T00:00:00Z"
sources:
  - id: design
    resource: "DESIGN.md"
    title: "nasa-mcp design"
    author: "team:nasa-mcp"
  - id: research
    resource: "RESEARCH.md"
    title: "nasa-mcp research notes (upstream services, 2026-11-27)"
    author: "team:nasa-mcp"
  - id: catalog
    resource: "src/nasa_mcp/providers/catalog.py"
    title: "nasa-mcp service catalogue"
    author: "team:nasa-mcp"
  - id: osdr-docs
    resource: "https://www.nasa.gov/osdr-public-api-page/"
    title: "OSDR public API"
    author: "team:nasa"
status: stable
stale_after: "2027-05-27T00:00:00Z"
---

<!--
SPDX-FileCopyrightText: 2026 Tyson Lee Swetnam
SPDX-License-Identifier: CC-BY-4.0
-->

# NASA OSDR (`osdr`)

Space biology and GeneLab studies with their ISA-Tab metadata and data files.

## Endpoint

`https://osdr.nasa.gov/osdr/data/search`, `/osd/meta/{n}` and `/osd/files/{n}` (RESEARCH.md §14).

## Key use

None. This service is called on its own host; it does not spend api.nasa.gov quota.

## Tools

| Tool | What it returns |
| --- | --- |
| `nasa_osdr_search` | studies matching terms in OSDR/GeneLab (`cgene`, default) or the federated GEO, PRIDE or MG-RAST indexes: accession, title, organism, mission, assay type, release date |
| `nasa_osdr_study` | one study's metadata: description, factors, assays, organisms, people and publications (DOI, PubMed) |
| `nasa_osdr_files` | one study's data files with category, size and download URL |

Inputs and result fields: [Tool reference](../tools/reference.md).

## Quirks handled

* Without a source type, search mixes in external indexes ("mouse liver": 1,657 hits instead of
  43); the server sends `type=cgene` by default.
* Search hits use Elasticsearch shapes with keys containing spaces; they are mapped to camelCase.
* An unknown study answers **HTTP 200** with `hits: 0`; the server reports `not_found`.
* File pages are 1-based (`page=0` returns nothing); file `remote_url`s are relative and are made
  absolute on `https://osdr.nasa.gov`.
* Large files should be downloaded outside the chat; the server returns URLs only.
* Study metadata and file lists are cached 1 day (`static`).

## Citation

`source.citation`:

> NASA Open Science Data Repository (https://osdr.nasa.gov/); cite each study by its OSD accession and DOI.
