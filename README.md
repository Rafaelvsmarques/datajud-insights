# DataJud Insights

**Metadados judiciais sintéticos / Synthetic judicial metadata analytics**

An offline analytics portfolio MVP inspired by the structure of Brazil's public DataJud API. It validates a synthetic Elasticsearch-shaped response, excludes duplicates and conflicts, aggregates records and movements, and generates reproducible JSON, CSV and an offline HTML dashboard. The fixture is invented; no real court record, case number, personal information or CNJ credential is included.

## Quick start / Início rápido

Python 3.10+; no dependencies, network, credentials, accounts or paid services.

```bash
python -m datajud_insights --output output
```

Open the generated output/dashboard.html in your browser, or inspect report.json and CSV files in a spreadsheet. Windows users may replace python with py. To generate in another folder or use a compatible synthetic fixture:

```bash
python -m datajud_insights --input datajud_insights/fixtures/sample.json --output example-report
```

Use a fresh output folder. Existing generated files are protected unless --force is explicitly specified. Do not use real cases or personal data as input.

## Português

### Objetivo e indicadores

Laboratório de engenharia de dados para praticar leitura de uma resposta de busca em formato semelhante ao Elasticsearch, validação de registros, qualidade e agregação. As siglas de tribunais são apenas rótulos de categorias no conjunto fictício; os códigos de classes e movimentos foram inventados para este projeto e **não** representam as Tabelas Processuais Unificadas oficiais.

O relatório separa registros recebidos, inválidos, duplicados, conflitos excluídos e registros aceitos. Agrupa por tribunal, código de classe e ano de ajuizamento, com valores ausentes ou inválidos contabilizados como unknown. Movimentações são agregadas por mês UTC.

A aplicação não calcula prazo, tempestividade, encerramento de processo, produtividade de tribunal ou qualquer conclusão jurídica. Os números não representam estatísticas reais do Judiciário.

## English

This project illustrates a reproducible offline data pipeline for validating DataJud-shaped metadata. It separates data quality issues from aggregates, counts accepted synthetic record IDs, groups by court label, demo class code and filing year, and summarizes movement events by month. The sample is synthetic, not representative, and does not identify any actual proceedings or provide legal conclusions.

## Outputs

| File | Content |
|---|---|
| report.json | Versioned structured report, warning, source hash, independent and joint aggregates, quality counts |
| cases_by_group.csv | Tribunal / demo class / filing year counts |
| monthly_movements.csv | Movement counts by UTC month, including unknown |
| quality.csv | Data quality indicators |
| dashboard.html | Standalone accessible aggregate tables and CSS bars, no network dependencies |

## Counting rules and reproducibility

- Require an explicit synthetic_fixture marker and hits.hits list; reject unmarked/live-format inputs.
- Valid hit identity requires matching _id and _source.id beginning with SYNTHETIC-RECORD-, deliberately non-real numeroProcesso identifiers beginning with SYNTHETIC-CASE-, and fixture-only nivelSigilo=0. Additional unsupported source fields reject the hit. The fixture uses a small subset of the reference schema.
- Group valid hits by _id. Identical canonical source objects count once; if two valid sources with the same ID conflict, exclude the entire valid group. This counts synthetic origin/record identities; it is not a count of unique legal proceedings.
- Demo class and movement codes use a project-defined numeric range (900000–999999); this is not a CNJ or TPU reserved range. Missing or unsuitable class code enters the unknown bucket. No real case IDs or source labels are exported.
- Dates in YYYY-MM-DD are calendar dates; timezone-aware ISO timestamps normalize to UTC. Invalid or timezone-naive timestamps become unknown. Empty months are not filled with inferred zero.
- For each accepted record, identical canonical movement objects collapse to one, without implying that two similar legal events are actually one. Invalid movement entries are excluded and counted; a missing/oversized movement list is tracked separately from an empty list.
- Reported hit count and relation, when valid, are preserved separately from received hits. A missing or invalid timeout flag is unknown. Even an equal reported count does not establish population completeness; this is only one received fixture.
- Every generated report contains only aggregated dimensions and quality counts; its SHA-256 fingerprints the exact input bytes. Fixed sort ordering, no current timestamps and deterministic CSV/JSON/HTML make repeats byte-identical for the same input.

### Synthetic sample results

The committed sample contains 9 hit rows: 5 distinct accepted records, 1 repeated row, 1 invalid hit, and 2 rows excluded for one conflicting record ID. There are 7 accepted movement items (one unknown month). These numbers describe the invented fixture only.

## Architecture

```mermaid
flowchart LR
    Fixture[Synthetic ES-shaped JSON] --> Validate[Schema / limits / identity validation]
    Validate --> Quality[Quality counters]
    Validate --> Dedup[Exact dedupe and conflict exclusion]
    Dedup --> Aggregate[Independent and grouped aggregates]
    Aggregate --> Reports[JSON / CSV / offline HTML]
    Quality --> Reports
```

No client is implemented for the real public API: this decision reduces privacy and access risks and avoids untested network behavior. The local parser is intentionally fixture-specific, not a general-purpose parser for the full CNJ schema.

## Official reference documentation

The project uses field names and response structure informed by these official documentation pages (not downloaded judicial records):

- [CNJ DataJud API Pública](https://www.cnj.jus.br/api-publica/) — context of public metadata, protection of restricted information and use conditions.
- [DataJud Wiki: API Pública](https://datajud-wiki.cnj.jus.br/api-publica/) — scope and terms-of-use context.
- [DataJud Wiki: Glossário](https://datajud-wiki.cnj.jus.br/api-publica/glossario/) — field names/types for court, filing date, class and movements.
- [DataJud Wiki: Acesso](https://datajud-wiki.cnj.jus.br/api-publica/acesso/) — public API authentication using a CNJ-issued key that may change. No key is copied to this repository; no live API request was made.
- [DataJud Wiki: Considerações finais](https://datajud-wiki.cnj.jus.br/api-publica/consideracoes_finais/) — search support based on the Elasticsearch pattern.

Before any future real integration, independently review current access conditions, security requirements and data minimization measures. This repository does not implement or validate legal compliance.

## Tests

```bash
python -m unittest discover -v
```

Validation: **15 automated tests passed** locally (Python 3.12.16), including reconciliation, conflict exclusion, timezone normalization, sample privacy checks, reproducible exports, malformed input and CLI subprocess. CI workflow included; remote CI not asserted. HTML was generated and inspected as text, not through automated browser rendering.

## Roadmap and limitations

- Offline synthetic scope, 2 MiB input limit, at most 5,000 hits and 500 movement items per accepted record.
- No real API client, pagination, network query, caching, judicial document or party processing, deadline calculation, legal advice or operational statistics.
- Future: independently validate a lawful access plan, implement bounded read-only integration with current official endpoint allowlist and runtime-only credentials if authorized, apply privacy filtering, test pagination/partial results and disclose population/coverage limitations.
- Add accessibility and browser rendering checks, more fixture variants, streaming input for larger synthetic datasets and explicit fixture schema version validation.
- No Docker needed for this local script; no services purchased.

See [security](SECURITY.md), [AI usage](AI_USAGE.md) and [interview guide](INTERVIEW_GUIDE.md). MIT license.
