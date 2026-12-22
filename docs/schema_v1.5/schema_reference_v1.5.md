# Data Snapshot Metadata Schema v1.5 Reference

<!-- Generated from DataSnapshotMetadata. Do not edit manually. -->

Represent canonical metadata for one data snapshot.

Schema version: `1.5`

## Validation and serialization

- Python is the canonical validator. JSON Schema enforces exported structural rules; format assertions require a format-aware validator.
- Python additionally applies NFC normalization, outer whitespace trimming, and stable exact deduplication.
- Python additionally checks URI syntax before URL normalization, language-tag casing and uniqueness, calendar dates, and chronological ordering.
- Missing and null values are equivalent. Serialize records with exclude_none=True to omit unavailable values.
- External registry membership, source-grounding, and semantic correctness are not validated. Unpinned code-list metadata identifies a syntax authority only.

## Standards relationship labels

The `Standards / code list` entries use the following labels to describe reviewed semantic alignments. These labels do not assert validation or automatic conversion behavior.

| Label | Meaning |
|---|---|
| `exact` | The standard term has the same essential meaning and intended use as the local field. |
| `close` | The meanings substantially overlap, with a bounded difference in scope or application. |
| `standard_broader` | The standard term covers the local field plus other meanings. |
| `standard_narrower` | The standard term covers only part of the local field. |
| `related_structural` | The standard offers a useful relationship or modeling pattern but is not a semantic equivalent. |

## Snapshot fields

Fields are grouped by purpose.

Each block is one possible field value. Examples for different fields are independent and should not be combined into a record automatically. They illustrate the schema and do not constrain accepted values. URIs under example.org are illustrative placeholders.

### Identity and discovery

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `title` | `string \| null` | no | `null` | minLength: 1; pattern: \S | [http://purl.org/dc/terms/title](http://purl.org/dc/terms/title) (exact)<br>[https://schema.org/name](https://schema.org/name) (exact) |
| `document_label` | `string \| null` | no | `null` | minLength: 1; pattern: \S | [https://jats.nlm.nih.gov/publishing/tag-library/1.3/element/label.html](https://jats.nlm.nih.gov/publishing/tag-library/1.3/element/label.html) (close)<br>[https://schema.org/identifier](https://schema.org/identifier) (standard_broader) |
| `subject_domains` | `array[string] \| null` | no | `null` | minItems: 1 | [http://purl.org/dc/terms/subject](http://purl.org/dc/terms/subject) (standard_broader)<br>[https://schema.org/about](https://schema.org/about) (standard_broader) |
| `subject_summary` | `string \| null` | no | `null` | minLength: 1; pattern: \S | [https://schema.org/abstract](https://schema.org/abstract) (close)<br>[http://purl.org/dc/terms/description](http://purl.org/dc/terms/description) (standard_broader) |
| `panel_titles` | `array[string] \| null` | no | `null` | minItems: 1 | [https://jats.nlm.nih.gov/publishing/tag-library/1.3/element/fig-group.html](https://jats.nlm.nih.gov/publishing/tag-library/1.3/element/fig-group.html) (close)<br>[https://schema.org/hasPart](https://schema.org/hasPart) (related_structural) |

#### Field definitions and examples

##### `title`

**Definition**

The primary title, caption, or heading that identifies the data snapshot.

**Examples**

```json
"Inflation Rate by Country"
```

```json
"Annual Government Expenditure"
```

```json
"Monthly labor income in Afghanistan and remittances from abroad"
```

```json
"Table 6: Determinants of illegal land reallocation at village level"
```


##### `document_label`

**Definition**

An exact visible label assigned to the snapshot within its source document, such as `Table 3`, `Figure 4.2`, or `Annex B`. Do not use a title, caption, page number, filename, or identifier inferred from document position.

**Examples**

```json
"Figure 3"
```

```json
"Table 4.2"
```

```json
"Annex B"
```

```json
"Exhibit 7"
```


##### `subject_domains`

**Definition**

The broad thematic, policy, or sectoral domain represented by the snapshot.

**Examples**

```json
[
  "Education"
]
```

```json
[
  "Health"
]
```

```json
[
  "Macroeconomics"
]
```

```json
[
  "Agriculture"
]
```

```json
[
  "Forced Displacement"
]
```


##### `subject_summary`

**Definition**

A concise summary describing the primary analytical subject or purpose of the snapshot.

**Examples**

```json
"Trends in primary school enrollment"
```

```json
"Distribution of humanitarian funding"
```

```json
"Comparison of poverty rates across regions"
```


##### `panel_titles`

**Definition**

The title or heading of an individual panel within a multi-panel snapshot.

Populate only when panel titles are explicitly present.

**Examples**

```json
[
  "(A) Poverty Rate"
]
```

```json
[
  "(B) Literacy Rate"
]
```

```json
[
  "Monthly Returns"
]
```


### Subject and semantics

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `variables` | `array[Variable] \| null` | no | `null` | minItems: 1 | [https://schema.org/variableMeasured](https://schema.org/variableMeasured) (close)<br>[https://ddialliance.org/Specification/DDI-Lifecycle/3.3/](https://ddialliance.org/Specification/DDI-Lifecycle/3.3/) (close) |
| `dimensions` | `array[Dimension] \| null` | no | `null` | minItems: 1 | [https://sdmx.org/](https://sdmx.org/) (close)<br>[https://ddialliance.org/Specification/DDI-Lifecycle/3.3/](https://ddialliance.org/Specification/DDI-Lifecycle/3.3/) (close) |
| `population_group` | `string \| null` | no | `null` | minLength: 1; pattern: \S | [https://docs.ddialliance.org/DDI-Lifecycle/3.3/xmlschema/schemas/conceptualcomponent_xsd/elements/Universe.html](https://docs.ddialliance.org/DDI-Lifecycle/3.3/xmlschema/schemas/conceptualcomponent_xsd/elements/Universe.html) (close)<br>[https://schema.org/populationType](https://schema.org/populationType) (close) |

#### Field definitions and examples

##### `variables`

**Definition**

Measured quantities, indicators, metrics, or outcomes and their applicable qualifiers. Use variables for what is measured and dimensions for the characteristics that classify or organize observations. Populate `name` when the measured concept can be identified; otherwise omit it rather than using a unit, `%`, `Value`, `Unknown`, or another placeholder. Retain an unnamed variable only when it has a unit, currency, or statistical form. Preserve each complete displayed unit or scale expression. When one applicable currency is supported, repeat it in `currency`; when the expression combines currencies or no single currency is supported, leave `currency` unset. Record a supported magnitude in `unit.multiplier_exponent`. Analytical roles, axis roles, and multi-axis assignments require a named variable. Repeat shared qualifiers on every variable to which they apply.

**Examples**

```json
[
  {
    "name": "GDP Growth"
  }
]
```

```json
[
  {
    "name": "Inflation"
  }
]
```

```json
[
  {
    "name": "Literacy Rate"
  }
]
```

```json
[
  {
    "name": "Refugee Population"
  }
]
```

```json
[
  {
    "name": null,
    "unit": {
      "source_text": "%"
    }
  }
]
```

```json
[
  {
    "name": "Share of households",
    "statistical_forms": [
      {
        "normalized_value": "percentage",
        "source_text": "Share"
      }
    ],
    "unit": {
      "code": "P1",
      "source_text": "%"
    }
  }
]
```

```json
[
  {
    "currency": {
      "code": "USD",
      "source_text": "US$"
    },
    "name": "Budgeted cost",
    "unit": {
      "source_text": "US$"
    }
  }
]
```

```json
[
  {
    "name": "Monthly returns",
    "statistical_forms": [
      {
        "normalized_value": "change",
        "source_text": "% change"
      }
    ],
    "unit": {
      "code": "P1",
      "source_text": "%"
    }
  }
]
```

```json
[
  {
    "name": "pce_residual",
    "statistical_forms": [
      {
        "normalized_value": "confidence_interval",
        "source_text": "95% CI"
      }
    ]
  }
]
```

```json
[
  {
    "name": "Tariff rate",
    "statistical_forms": [
      {
        "normalized_value": "rate",
        "source_text": "Tariff rate"
      }
    ],
    "unit": {
      "source_text": "ad-valorem in %"
    }
  }
]
```

```json
[
  {
    "name": "Amount",
    "unit": {
      "multiplier_exponent": 6,
      "source_text": "US$m/SDRm"
    }
  }
]
```

```json
[
  {
    "currency": {
      "code": "USD",
      "source_text": "US$"
    },
    "name": "Revenue",
    "unit": {
      "multiplier_exponent": 6,
      "source_text": "US$ millions"
    }
  },
  {
    "currency": {
      "code": "USD",
      "source_text": "US$"
    },
    "name": "Operating cost",
    "unit": {
      "multiplier_exponent": 6,
      "source_text": "US$ millions"
    }
  }
]
```


##### `dimensions`

**Definition**

Characteristics that classify, group, or organize observations, together with their categories and table presentation. Use a dimension for year, geography, sex, sector, scenario, and similar groupings; use a variable for the quantity being measured.

**Examples**

```json
[
  {
    "name": "Country"
  }
]
```

```json
[
  {
    "name": "Year"
  }
]
```

```json
[
  {
    "name": "Education Level"
  }
]
```

```json
[
  {
    "name": "Industry Sector"
  }
]
```

```json
[
  {
    "name": "Scenario"
  }
]
```

```json
[
  {
    "name": "Country",
    "presentation_roles": [
      "row"
    ]
  }
]
```

```json
[
  {
    "name": "Indicator",
    "presentation_roles": [
      "row"
    ]
  }
]
```

```json
[
  {
    "name": "Sector",
    "presentation_roles": [
      "row"
    ]
  }
]
```

```json
[
  {
    "name": "Year",
    "presentation_roles": [
      "column"
    ]
  }
]
```

```json
[
  {
    "name": "Region",
    "presentation_roles": [
      "column"
    ]
  }
]
```

```json
[
  {
    "name": "Funding Source",
    "presentation_roles": [
      "column"
    ]
  }
]
```


##### `population_group`

**Definition**

The human population, beneficiary group, or demographic group that is the primary subject of the represented data. This field describes who the data are about. Do not use it for companies, institutions, products, locations, or mixed entity classes, and do not repeat a population category used only to disaggregate observations.

**Examples**

```json
"Refugees"
```

```json
"Children under five"
```

```json
"Female respondents"
```

```json
"Host communities"
```

```json
"Technical education graduates"
```


### Temporal context

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `temporal_coverage` | `TemporalCoverage \| null` | no | `null` |  | [https://schema.org/temporalCoverage](https://schema.org/temporalCoverage) (exact)<br>[http://purl.org/dc/terms/temporal](http://purl.org/dc/terms/temporal) (close) |

#### Field definitions and examples

##### `temporal_coverage`

**Definition**

When the represented data apply and the interval between successive represented-data time points.

**Examples**

```json
{
  "period": {
    "end": "2020",
    "precision": "year",
    "relation": "interval",
    "source_text": "2015–2020",
    "start": "2015"
  }
}
```

```json
{
  "period": {
    "source_text": "FY2023"
  }
}
```

```json
{
  "period": {
    "precision": "month",
    "relation": "point",
    "source_text": "January 2024",
    "start": "2024-01"
  }
}
```

```json
{
  "reporting_interval": {
    "normalized_value": "annual",
    "source_text": "Annual"
  }
}
```

```json
{
  "reporting_interval": {
    "normalized_value": "monthly",
    "source_text": "Monthly"
  }
}
```

```json
{
  "reporting_interval": {
    "normalized_value": "quarterly",
    "source_text": "Quarterly"
  }
}
```

```json
{
  "reporting_interval": {
    "normalized_value": "daily",
    "source_text": "Daily"
  }
}
```


### Spatial context

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `geographic_coverage` | `GeographicCoverage \| null` | no | `null` |  | [https://schema.org/spatialCoverage](https://schema.org/spatialCoverage) (exact)<br>[http://purl.org/dc/terms/spatial](http://purl.org/dc/terms/spatial) (exact) |

#### Field definitions and examples

##### `geographic_coverage`

**Definition**

The snapshot's overall geographic scope, additional named locations, and reporting level. Keep these meanings separate: `scope` is the coverage area, `locations` are specific places represented within it, and `level` is the granularity at which observations are reported.

**Examples**

```json
{
  "scope": {
    "m49_code": "001",
    "name": "Global",
    "source_text": "Global"
  }
}
```

```json
{
  "scope": {
    "iso3_code": "KEN",
    "name": "Kenya",
    "source_text": "Kenya"
  }
}
```

```json
{
  "scope": {
    "m49_code": "202",
    "name": "Sub-Saharan Africa",
    "source_text": "Sub-Saharan Africa"
  }
}
```

```json
{
  "scope": {
    "name": "Latin America",
    "source_text": "Latin America"
  }
}
```

```json
{
  "locations": [
    {
      "iso3_code": "UGA",
      "name": "Uganda"
    }
  ]
}
```

```json
{
  "locations": [
    {
      "name": "Nairobi"
    }
  ]
}
```

```json
{
  "locations": [
    {
      "m49_code": "011",
      "name": "West Africa"
    }
  ]
}
```

```json
{
  "locations": [
    {
      "iso3_code": "BFA",
      "name": "Burkina Faso"
    }
  ]
}
```

```json
{
  "level": {
    "normalized_value": "country",
    "source_text": "Country"
  }
}
```

```json
{
  "level": {
    "source_text": "Province"
  }
}
```

```json
{
  "level": {
    "source_text": "District"
  }
}
```

```json
{
  "level": {
    "normalized_value": "site",
    "source_text": "Facility"
  }
}
```


### Measurement context

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `comparisons` | `array[string] \| null` | no | `null` | minItems: 1 |  |

#### Field definitions and examples

##### `comparisons`

**Definition**

An explicit comparative relationship or named benchmark, comparator, reference group, cohort, scenario, or entity against which represented data are compared. Record the complete relation when visible, such as `Treatment vs Control`, or a named standalone benchmark. Do not use this field for totals, ordinary cross-tab categories, dimensions, or measures that merely appear together without an explicit comparison.

**Examples**

```json
[
  "Male vs Female"
]
```

```json
[
  "Rural vs Urban"
]
```

```json
[
  "Baseline vs Endline"
]
```

```json
[
  "Treatment vs Control"
]
```

```json
[
  "Before vs After"
]
```

```json
[
  "Low-income vs Middle-income vs High-income"
]
```

```json
[
  "Europe & Central Asia benchmark"
]
```

```json
[
  "Sub-Saharan Africa benchmark"
]
```


### Structural organization

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `visualization_types` | `array[VisualizationTypeTerm] \| null` | no | `null` | minItems: 1 | [http://purl.org/dc/terms/type](http://purl.org/dc/terms/type) (standard_broader)<br>[https://schema.org/additionalType](https://schema.org/additionalType) (standard_broader) |

#### Field definitions and examples

##### `visualization_types`

**Definition**

Visualization forms used to encode the represented data. Types may coexist. For a composite or multi-panel artifact, record `composite_figure` and each identifiable component type, such as `line_chart` and `map`. Use the most specific supported `normalized_value` for each form. Use `source_text` for wording in the snapshot that explicitly names the form. Preserve an explicitly written unfamiliar type in `source_text` alone. Return `null` when there is no supported vocabulary value or explicit label. Use `panel_titles` for explicit panel headings.

**Examples**

```json
[
  {
    "normalized_value": "bar_chart"
  }
]
```

```json
[
  {
    "normalized_value": "bar_chart",
    "source_text": "Bar Graph"
  }
]
```

```json
[
  {
    "source_text": "Waffle chart"
  }
]
```

```json
null
```

```json
[
  {
    "normalized_value": "bar_chart",
    "source_text": "Bar chart"
  }
]
```

```json
[
  {
    "normalized_value": "line_chart",
    "source_text": "Line chart"
  }
]
```

```json
[
  {
    "normalized_value": "table",
    "source_text": "Table"
  }
]
```

```json
[
  {
    "normalized_value": "map",
    "source_text": "Map"
  }
]
```

```json
[
  {
    "normalized_value": "heatmap",
    "source_text": "Heatmap"
  }
]
```

```json
[
  {
    "normalized_value": "composite_figure"
  },
  {
    "normalized_value": "line_chart"
  },
  {
    "normalized_value": "map"
  }
]
```

```json
[
  {
    "normalized_value": "composite_figure",
    "source_text": "Composite figure: line charts and map"
  }
]
```

```json
[
  {
    "normalized_value": "population_pyramid"
  }
]
```

```json
[
  {
    "normalized_value": "composite_figure"
  },
  {
    "normalized_value": "flow_map"
  },
  {
    "normalized_value": "sankey_diagram"
  }
]
```


### Provenance and attribution

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `provenance` | `Provenance \| null` | no | `null` |  |  |
| `languages` | `array[Language] \| null` | no | `null` | minItems: 1 | [https://schema.org/inLanguage](https://schema.org/inLanguage) (exact)<br>[http://purl.org/dc/terms/language](http://purl.org/dc/terms/language) (exact) |
| `interpretive_notes` | `array[string] \| null` | no | `null` | minItems: 1 | [http://purl.org/dc/terms/description](http://purl.org/dc/terms/description) (standard_broader)<br>[https://schema.org/description](https://schema.org/description) (standard_broader) |

#### Field definitions and examples

##### `provenance`

**Definition**

The named dataset, survey, publication, organization, or credited agent from which the represented data originate or which is explicitly credited with producing the snapshot artifact.

Use `sources` for represented-data derivation sources and `attributions` for credited agents; include an attribution role when it is explicit. Do not copy the parent document's authors or publisher into this field solely because they are associated with the document; the source or attribution must be explicitly relevant to the snapshot or its represented data.

**Examples**

```json
{
  "sources": [
    {
      "name": "World Development Indicators"
    }
  ]
}
```

```json
{
  "sources": [
    {
      "name": "DHS"
    }
  ]
}
```

```json
{
  "sources": [
    {
      "name": "UNHCR Registration Data"
    }
  ]
}
```

```json
{
  "sources": [
    {
      "name": "National Census"
    }
  ]
}
```

```json
{
  "attributions": [
    {
      "name": "Map Design Unit",
      "role": {
        "source_text": "Map maker"
      }
    }
  ]
}
```


##### `languages`

**Definition**

The language used within the snapshot.

**Examples**

```json
[
  {
    "source_text": "English",
    "tag": "en"
  }
]
```

```json
[
  {
    "source_text": "French",
    "tag": "fr"
  }
]
```

```json
[
  {
    "source_text": "Arabic",
    "tag": "ar"
  }
]
```


##### `interpretive_notes`

**Definition**

Explanatory, methodological, uncertainty, or provenance statements explicitly provided within the snapshot that aid interpretation or traceability.

This field may preserve complete notes containing sample-size statements, explanations of confidence intervals, standard errors or uncertainty bands, and footer statements that include an artifact date or production credit. It retains the statement as text; it does not create separate structured fields for sample size, uncertainty representation, or artifact publication date.

Populate only when such notes are explicitly present.

**Examples**

```json
[
  "Values are provisional."
]
```

```json
[
  "Estimates exclude informal employment."
]
```

```json
[
  "Data collected using 2022 census boundaries."
]
```

```json
[
  "Sample: 1,204 respondents."
]
```

```json
[
  "Shaded areas show 95% confidence intervals."
]
```

```json
[
  "Prepared by the Map Design Unit, March 2024."
]
```


### Project and operational context

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `project` | `Project \| null` | no | `null` |  | [https://schema.org/Project](https://schema.org/Project) (standard_narrower)<br>[https://iatistandard.org/en/iati-standard/203/activity-standard/](https://iatistandard.org/en/iati-standard/203/activity-standard/) (close) |
| `intervention_types` | `array[string] \| null` | no | `null` | minItems: 1 |  |
| `financing` | `Financing \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `project`

**Definition**

Associated project, program, operation, or initiative.

**Examples**

```json
{
  "name": "Niger - COVID-19 Emergency Response Project"
}
```

```json
{
  "name": "Jordan Health Sector Reform Project"
}
```

```json
{
  "name": "Lebanon - Health Resilience Project"
}
```


##### `intervention_types`

**Definition**

The intervention, service, policy, or operational activity represented.

**Examples**

```json
[
  "Cash Transfer"
]
```

```json
[
  "Vaccination"
]
```

```json
[
  "School Construction"
]
```


##### `financing`

**Definition**

Project-financing measures, funders, and instruments.

**Examples**

```json
{
  "measures": [
    "Project Cost"
  ]
}
```

```json
{
  "measures": [
    "Disbursement"
  ]
}
```

```json
{
  "measures": [
    "Financing Gap"
  ]
}
```

```json
{
  "measures": [
    "Budget Allocation"
  ]
}
```

```json
{
  "funders": [
    {
      "name": "IDA"
    }
  ]
}
```

```json
{
  "funders": [
    {
      "name": "IBRD"
    }
  ]
}
```

```json
{
  "funders": [
    {
      "name": "Government"
    }
  ]
}
```

```json
{
  "funders": [
    {
      "name": "European Union"
    }
  ]
}
```

```json
{
  "instruments": [
    {
      "source_text": "Grant"
    }
  ]
}
```

```json
{
  "instruments": [
    {
      "source_text": "Loan"
    }
  ]
}
```

```json
{
  "instruments": [
    {
      "source_text": "Credit"
    }
  ]
}
```

```json
{
  "instruments": [
    {
      "source_text": "Trust Fund"
    }
  ]
}
```


### Analytical and methodological context

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `analysis_methods` | `array[string] \| null` | no | `null` | minItems: 1 | [https://schema.org/measurementTechnique](https://schema.org/measurementTechnique) (related_structural)<br>[http://www.w3.org/ns/prov#Activity](http://www.w3.org/ns/prov#Activity) (related_structural) |
| `data_collection_methods` | `array[CodedTerm] \| null` | no | `null` | minItems: 1 | [https://docs.ddialliance.org/DDI-Lifecycle/3.3/model/composite-types/ModeOfCollectionType/](https://docs.ddialliance.org/DDI-Lifecycle/3.3/model/composite-types/ModeOfCollectionType/) (exact)<br>[https://schema.org/measurementMethod](https://schema.org/measurementMethod) (close) |

#### Field definitions and examples

##### `analysis_methods`

**Definition**

The analytical, statistical, or computational method used to produce the reported results.

Populate only when explicitly stated.

**Examples**

```json
[
  "Difference-in-Differences"
]
```

```json
[
  "Regression"
]
```

```json
[
  "Tobit model"
]
```

```json
[
  "Cost-Benefit Analysis"
]
```


##### `data_collection_methods`

**Definition**

The method or instrument used to collect the underlying data.

Populate only when explicitly stated.

**Examples**

```json
[
  {
    "source_text": "Household Survey"
  }
]
```

```json
[
  {
    "source_text": "Administrative Records"
  }
]
```

```json
[
  {
    "source_text": "Key Informant Interviews"
  }
]
```

```json
[
  {
    "source_text": "Census"
  }
]
```


### Cataloging and curation

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `idno` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `curator_notes` | `array[string] \| null` | no | `null` | minItems: 1 |  |

#### Field definitions and examples

##### `idno`

**Definition**

Identifier assigned to this snapshot record by the catalog. The catalog manages uniqueness. Image extraction leaves this field unset.

**Examples**

```json
"snapshot-000123"
```


##### `curator_notes`

**Definition**

Notes added by human curators during record review or cataloging. They can document corrections, decisions, or unresolved questions. Record interpretive statements visible in the snapshot in `interpretive_notes`. Image extraction leaves this field unset.

**Examples**

```json
[
  "Checked the reporting period against the source document."
]
```


## Referenced Types

Each block is one possible field value. Examples for different fields are independent and should not be combined into a record automatically. They illustrate the schema and do not constrain accepted values. URIs under example.org are illustrative placeholders.

### AnalyticalRole

Identify an explicit role in a statistical analysis.

`outcome`, `predictor`, `instrumental`, `control`

### Attribution

Represent a named agent and its optional explicit attribution role.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `name` | `string` | yes | — | minLength: 1; pattern: \S |  |
| `identifiers` | `array[Identifier] \| null` | no | `null` | minItems: 1 |  |
| `role` | `CodedTerm \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `name`

**Definition**

Source-visible entity name.

**Examples**

```json
"Map Design Unit"
```

```json
"National Statistics Office"
```


##### `identifiers`

**Definition**

Assigned entity identifiers.

**Examples**

```json
[
  {
    "scheme": "https://example.org/entities",
    "value": "ENTITY-001"
  }
]
```


##### `role`

**Definition**

Explicit source-grounded agent role.

**Examples**

```json
{
  "source_text": "Map maker"
}
```

```json
{
  "source_text": "Producer"
}
```


### AxisDimension

Identify a Cartesian axis dimension.

`x`, `y`

### AxisPosition

Identify the side of a plot where an axis appears.

`top`, `bottom`, `left`, `right`

### AxisRole

Identify a variable's ordinary Cartesian axis in a figure.

`x_axis`, `y_axis`

### CategoryGroup

Represent one explicit nonrecursive category grouping.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `name` | `string` | yes | — | minLength: 1; pattern: \S |  |
| `categories` | `array[CodedTerm]` | yes | — | minItems: 1 |  |

#### Field definitions and examples

##### `name`

**Definition**

Explicit category-group heading.

**Examples**

```json
"Violation of the right to liberty"
```


##### `categories`

**Definition**

Categories directly contained by the group.

**Examples**

```json
[
  {
    "source_text": "Arbitrary arrests"
  },
  {
    "source_text": "Abductions"
  }
]
```


### CodedTerm

Represent source wording with optional exact vocabulary identifiers.

- At least one of source_text, code, or uri must be non-null.

- Code and scheme must be non-null together.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `code` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `scheme` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `uri` | `uri \| null` | no | `null` | minLength: 1; pattern: ^[A-Za-z][A-Za-z0-9+.-]*:(?://(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|:)*@)?(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})*\|\[[A-Za-z0-9:.!$&'()*+,;=_~-]+\])(?::[0-9]*)?(?:/(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])*)*\|/(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])+(?:/(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])*)*)?\|(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])+(?:/(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])*)*\|)(?:\?(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])\|[/?])*)?(?:#(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])\|[/?])*)?$; format: uri |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact text or symbol visible in the snapshot that explicitly expresses the value represented by this object. Omit it when the value is inferred from visual form, structure, or context rather than transcribed.

**Examples**

```json
"Grant"
```

```json
"District"
```


##### `code`

**Definition**

Code in the named scheme.

**Examples**

```json
"110"
```


##### `scheme`

**Definition**

Code-list or vocabulary identifier.

**Examples**

```json
"IATI Finance Type"
```


##### `uri`

**Definition**

Authoritative URI for the represented concept.

**Examples**

```json
"https://example.org/concepts/TERM-001"
```


### Currency

Represent a displayed currency and optional ISO 4217 code.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string` | yes | — | minLength: 1; pattern: \S |  |
| `code` | `string \| null` | no | `null` | pattern: ^[A-Z]{3}$ | [ISO ISO 4217](https://www.iso.org/iso-4217-currency-codes.html); release: not pinned; syntax only |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact currency name, abbreviation, or symbol visible in the snapshot. When one applicable currency is supported, record it even when the same token also appears inside the complete `unit.source_text`; the repetition is intentional. If the unit expression combines multiple currencies or an ambiguous symbol cannot be resolved from snapshot evidence, preserve the complete unit expression and leave `currency` unset rather than forcing one value. Do not include noncurrency scale wording such as thousand or million.

**Examples**

```json
"US$"
```

```json
"$"
```

```json
"EUR"
```

```json
"JPY"
```


##### `code`

**Definition**

Uppercase ISO 4217 alphabetic code. Populate only when snapshot evidence deterministically identifies the currency; do not assume `USD` from an ambiguous `$` symbol alone.

**Examples**

```json
"USD"
```

```json
"EUR"
```

```json
"JPY"
```


### Dimension

Represent a classificatory dimension and its visible organization.

- At least one non-null value is required: name, categories, category_groups.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `name` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `categories` | `array[CodedTerm] \| null` | no | `null` | minItems: 1 | [http://www.w3.org/2004/02/skos/core#Concept](http://www.w3.org/2004/02/skos/core#Concept) (related_structural) |
| `category_groups` | `array[CategoryGroup] \| null` | no | `null` | minItems: 1 | [http://www.w3.org/2004/02/skos/core#broader](http://www.w3.org/2004/02/skos/core#broader) (related_structural) |
| `presentation_roles` | `array[PresentationRole] \| null` | no | `null` | minItems: 1 |  |

#### Field definitions and examples

##### `name`

**Definition**

The characteristic used to classify, group, or organize observations rather than the quantity being measured. Examples include year, country, sex, sector, and scenario. Repeated series or table headings that apply the same measure to different groups are normally dimension categories, not separate variables.

**Examples**

```json
"Country"
```

```json
"Year"
```

```json
"Education Level"
```

```json
"Industry Sector"
```

```json
"Scenario"
```


##### `categories`

**Definition**

The explicit labels or values belonging to the dimension, such as Male and Female for a sex dimension or Corporates and Households for a client-sector dimension.

**Examples**

```json
[
  {
    "source_text": "Male"
  },
  {
    "source_text": "Female"
  }
]
```

```json
[
  {
    "source_text": "Agriculture"
  },
  {
    "source_text": "Manufacturing"
  },
  {
    "source_text": "Services"
  }
]
```

```json
[
  {
    "source_text": "Kenya"
  },
  {
    "source_text": "Uganda"
  },
  {
    "source_text": "Tanzania"
  }
]
```

```json
[
  {
    "source_text": "Low"
  },
  {
    "source_text": "Medium"
  },
  {
    "source_text": "High"
  }
]
```


##### `category_groups`

**Definition**

One level of explicit category groups.

**Examples**

```json
[
  {
    "categories": [
      {
        "source_text": "Arbitrary arrests"
      },
      {
        "source_text": "Abductions"
      }
    ],
    "name": "Violation of the right to liberty"
  }
]
```


##### `presentation_roles`

**Definition**

How the dimension organizes a table. `row` means its categories vary downward through rows; `column` means they vary horizontally across columns. Assign the role from the direction in which the categories vary, not from the physical cell containing the dimension label. Do not use these roles for figure axes.

**Examples**

```json
[
  "row"
]
```

```json
[
  "column"
]
```


### EntityReference

Represent a named project, organization, source, or component.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `name` | `string` | yes | — | minLength: 1; pattern: \S |  |
| `identifiers` | `array[Identifier] \| null` | no | `null` | minItems: 1 |  |

#### Field definitions and examples

##### `name`

**Definition**

Source-visible entity name.

**Examples**

```json
"World Development Indicators"
```

```json
"DHS"
```

```json
"UNHCR Registration Data"
```

```json
"National Census"
```

```json
"Map Design Unit"
```


##### `identifiers`

**Definition**

Assigned entity identifiers.

**Examples**

```json
[
  {
    "scheme": "https://example.org/entities",
    "value": "ENTITY-001"
  }
]
```


### Financing

Group project-financing measures, funders, and instruments.

- At least one non-null value is required: measures, funders, instruments.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `measures` | `array[string] \| null` | no | `null` | minItems: 1 |  |
| `funders` | `array[EntityReference] \| null` | no | `null` | minItems: 1 | [https://schema.org/funder](https://schema.org/funder) (exact) |
| `instruments` | `array[CodedTerm] \| null` | no | `null` | minItems: 1 | [https://reference.iatistandard.org/en/iati-standard/203/codelists/financetype/](https://reference.iatistandard.org/en/iati-standard/203/codelists/financetype/) (close) |

#### Field definitions and examples

##### `measures`

**Definition**

The financial quantity or funding-related measure represented by the snapshot.

**Examples**

```json
[
  "Project Cost"
]
```

```json
[
  "Disbursement"
]
```

```json
[
  "Financing Gap"
]
```

```json
[
  "Budget Allocation"
]
```


##### `funders`

**Definition**

The organization or funding source providing financial support.

**Examples**

```json
[
  {
    "name": "IDA"
  }
]
```

```json
[
  {
    "name": "IBRD"
  }
]
```

```json
[
  {
    "name": "Government"
  }
]
```

```json
[
  {
    "name": "European Union"
  }
]
```


##### `instruments`

**Definition**

The financing mechanism associated with the represented activity.

**Examples**

```json
[
  {
    "source_text": "Grant"
  }
]
```

```json
[
  {
    "source_text": "Loan"
  }
]
```

```json
[
  {
    "source_text": "Credit"
  }
]
```

```json
[
  {
    "source_text": "Trust Fund"
  }
]
```


### GeographicCoverage

Group overall geographic scope, locations, and reporting level.

- At least one non-null value is required: scope, locations, level.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `scope` | `Place \| null` | no | `null` |  | [https://schema.org/spatialCoverage](https://schema.org/spatialCoverage) (exact) |
| `locations` | `array[GeographicLocation] \| null` | no | `null` | minItems: 1 | [https://schema.org/spatialCoverage](https://schema.org/spatialCoverage) (related_structural) |
| `level` | `GeographicLevelTerm \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `scope`

**Definition**

The overall geographic coverage or focus of the snapshot. Use `locations` for additional places represented within that coverage. A scope may be a country, region, aggregate, or other area and does not by itself state the reporting level.

**Examples**

```json
{
  "m49_code": "001",
  "name": "Global",
  "source_text": "Global"
}
```

```json
{
  "iso3_code": "KEN",
  "name": "Kenya",
  "source_text": "Kenya"
}
```

```json
{
  "m49_code": "202",
  "name": "Sub-Saharan Africa",
  "source_text": "Sub-Saharan Africa"
}
```

```json
{
  "name": "Latin America",
  "source_text": "Latin America"
}
```


##### `locations`

**Definition**

Additional named places represented within the snapshot. Record the overall coverage in `scope`, and use each location's `role` for its relation to the data. Assign identifiers to the place they identify; do not copy a parent area's code onto a child location.

**Examples**

```json
[
  {
    "iso3_code": "UGA",
    "name": "Uganda"
  }
]
```

```json
[
  {
    "name": "Nairobi"
  }
]
```

```json
[
  {
    "m49_code": "011",
    "name": "West Africa"
  }
]
```

```json
[
  {
    "iso3_code": "BFA",
    "name": "Burkina Faso"
  }
]
```


##### `level`

**Definition**

The geographic granularity at which observations are reported, such as country, province, district, or site. This describes the level of the data, not the overall coverage area, an individual place, or a location's semantic role.

**Examples**

```json
{
  "normalized_value": "country",
  "source_text": "Country"
}
```

```json
{
  "source_text": "Province"
}
```

```json
{
  "source_text": "District"
}
```

```json
{
  "normalized_value": "site",
  "source_text": "Facility"
}
```


### GeographicLevelTerm

Represent a known or source-only geographic reporting level.

- At least one non-null value is required: source_text, normalized_value.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `normalized_value` | `GeographicLevelValue \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact text visible in the snapshot that explicitly states the geographic level.

**Examples**

```json
"Country"
```

```json
"Province"
```

```json
"District"
```

```json
"Facility"
```


##### `normalized_value`

**Definition**

Approved normalized geographic level.

**Examples**

```json
"country"
```

```json
"administrative_area_1"
```

```json
"site"
```


### GeographicLevelValue

Enumerate approved normalized geographic levels.

`global`, `world_region`, `country`, `administrative_area_1`, `administrative_area_2`, `administrative_area_3`, `locality`, `site`

### GeographicLocation

Represent an additional named location and its optional role and type.

- At least one non-null value is required: source_text, name, iso3_code, subdivision_code, m49_code, identifiers.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `name` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `iso3_code` | `string \| null` | no | `null` | pattern: ^[A-Z]{3}$ | [ISO ISO 3166-1](https://www.iso.org/iso-3166-country-codes.html); release: not pinned; syntax only |
| `subdivision_code` | `string \| null` | no | `null` | pattern: ^[A-Z]{2}-[A-Z0-9]{1,3}$ | [ISO ISO 3166-2](https://www.iso.org/iso-3166-country-codes.html); release: not pinned; syntax only |
| `m49_code` | `string \| null` | no | `null` | pattern: ^[0-9]{3}$ | [United Nations M49](https://unstats.un.org/unsd/methodology/m49/); release: not pinned; syntax only |
| `identifiers` | `array[Identifier] \| null` | no | `null` | minItems: 1 |  |
| `role` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `type` | `CodedTerm \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact place expression visible in the snapshot. Preserve the displayed wording here; omit it when the place is inferred from structure or context rather than transcribed.

**Examples**

```json
"Global"
```

```json
"Kenya"
```

```json
"Sub-Saharan Africa"
```

```json
"Latin America"
```


##### `name`

**Definition**

Preferred normalized name for the place represented by `source_text` or by an authoritative identifier. This may standardize spelling or abbreviations and need not appear verbatim in the snapshot.

**Examples**

```json
"Kenya"
```

```json
"Sub-Saharan Africa"
```

```json
"Philippines"
```


##### `iso3_code`

**Definition**

ISO 3166-1 alpha-3 code for a country or area. Do not use World Bank aggregate or region codes.

**Examples**

```json
"KEN"
```

```json
"PHL"
```


##### `subdivision_code`

**Definition**

ISO 3166-2 subdivision code.

**Examples**

```json
"US-CA"
```


##### `m49_code`

**Definition**

UN M49 statistical-area code.

**Examples**

```json
"002"
```

```json
"202"
```


##### `identifiers`

**Definition**

Other authoritative identifiers.

**Examples**

```json
[
  {
    "scheme": "ISO 3166-1 alpha-3",
    "value": "KEN"
  }
]
```


##### `role`

**Definition**

The relation of this location to the represented data, such as country of origin, host country, destination, or reporting location. Record only a relation supported by the snapshot; this field does not describe what kind of place it is or the level at which data are reported.

**Examples**

```json
"Country of origin"
```

```json
"Host country"
```

```json
"Destination"
```

```json
"Reporting location"
```


##### `type`

**Definition**

The physical or administrative type of a named geographic location represented in the snapshot. This field describes what the location is; use `geographic_coverage.level` for the administrative or spatial level at which the snapshot's data are reported.

**Examples**

```json
{
  "source_text": "Refugee camp"
}
```

```json
{
  "source_text": "Hospital"
}
```

```json
{
  "source_text": "School"
}
```

```json
{
  "source_text": "District"
}
```


### Identifier

Represent a verified identifier and its optional authority context.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `value` | `string` | yes | — | minLength: 1; pattern: \S |  |
| `scheme` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `issuer` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `uri` | `uri \| null` | no | `null` | minLength: 1; pattern: ^[A-Za-z][A-Za-z0-9+.-]*:(?://(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|:)*@)?(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})*\|\[[A-Za-z0-9:.!$&'()*+,;=_~-]+\])(?::[0-9]*)?(?:/(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])*)*\|/(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])+(?:/(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])*)*)?\|(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])+(?:/(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])*)*\|)(?:\?(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])\|[/?])*)?(?:#(?:(?:(?:[A-Za-z0-9._~!$&'()*+,;=-]\|%[0-9A-Fa-f]{2})\|[:@])\|[/?])*)?$; format: uri |  |

#### Field definitions and examples

##### `value`

**Definition**

Identifier exactly as assigned in the snapshot or trusted metadata. Do not infer or manufacture it from its apparent pattern or from model knowledge.

**Examples**

```json
"P171254"
```

```json
"P178944"
```


##### `scheme`

**Definition**

Identifier scheme explicitly supplied by the snapshot, trusted metadata, or configured and verified enrichment. Do not infer it from the identifier's apparent pattern or from model knowledge.

**Examples**

```json
"World Bank project ID"
```


##### `issuer`

**Definition**

Issuing agent explicitly supplied by the snapshot, trusted metadata, or configured and verified enrichment. Do not infer it from model knowledge.

**Examples**

```json
"World Bank"
```


##### `uri`

**Definition**

Authoritative absolute URI supplied by the snapshot, trusted metadata, or configured and verified enrichment. Do not construct or infer it from model knowledge.

**Examples**

```json
"https://example.org/projects/P171254"
```


### Language

Represent a snapshot language using source text and/or BCP 47.

- At least one non-null value is required: source_text, tag.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `tag` | `string \| null` | no | `null` | minLength: 1; pattern: ^(?:(?:[A-Za-z]{2,3}(?:-[A-Za-z]{3}){0,3}\|[A-Za-z]{4}\|[A-Za-z]{5,8})(?:-[A-Za-z]{4})?(?:-(?:[A-Za-z]{2}\|[0-9]{3}))?(?:-(?:[A-Za-z0-9]{5,8}\|[0-9][A-Za-z0-9]{3}))*(?:-[0-9A-WY-Za-wy-z](?:-[A-Za-z0-9]{2,8})+)*(?:-[xX](?:-[A-Za-z0-9]{1,8})+)?\|[xX](?:-[A-Za-z0-9]{1,8})+\|en-GB-oed\|i-ami\|i-bnn\|i-default\|i-enochian\|i-hak\|i-klingon\|i-lux\|i-mingo\|i-navajo\|i-pwn\|i-tao\|i-tay\|i-tsu\|sgn-BE-FR\|sgn-BE-NL\|sgn-CH-DE\|art-lojban\|cel-gaulish\|no-bok\|no-nyn\|zh-guoyu\|zh-hakka\|zh-min\|zh-min-nan\|zh-xiang)$ | [IETF/IANA BCP 47](https://www.iana.org/assignments/language-subtag-registry/); release: not pinned; syntax only |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact text visible in the snapshot that explicitly names the language. Omit it when the language is inferred from the snapshot content.

**Examples**

```json
"English"
```

```json
"French"
```

```json
"Arabic"
```


##### `tag`

**Definition**

Canonical BCP 47 language tag.

**Examples**

```json
"en"
```

```json
"fr"
```

```json
"ar"
```


### MultiAxisAssignment

Bind a variable to one distinct axis in a multi-axis graph.

- x axes use top or bottom; y axes use left or right.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `dimension` | `AxisDimension` | yes | — |  |  |
| `position` | `AxisPosition` | yes | — |  |  |
| `position_index` | `integer` | yes | — |  |  |

#### Field definitions and examples

##### `dimension`

**Definition**

Cartesian dimension of the assigned axis.

**Examples**

```json
"x"
```

```json
"y"
```


##### `position`

**Definition**

Side of the plot where the assigned axis appears.

**Examples**

```json
"top"
```

```json
"bottom"
```

```json
"left"
```

```json
"right"
```


##### `position_index`

**Definition**

One-based order from the plotting area outward among axes on the same side.

**Examples**

```json
1
```

```json
2
```


### Place

Represent a source-grounded place with optional standard identifiers.

- At least one non-null value is required: source_text, name, iso3_code, subdivision_code, m49_code, identifiers.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `name` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `iso3_code` | `string \| null` | no | `null` | pattern: ^[A-Z]{3}$ | [ISO ISO 3166-1](https://www.iso.org/iso-3166-country-codes.html); release: not pinned; syntax only |
| `subdivision_code` | `string \| null` | no | `null` | pattern: ^[A-Z]{2}-[A-Z0-9]{1,3}$ | [ISO ISO 3166-2](https://www.iso.org/iso-3166-country-codes.html); release: not pinned; syntax only |
| `m49_code` | `string \| null` | no | `null` | pattern: ^[0-9]{3}$ | [United Nations M49](https://unstats.un.org/unsd/methodology/m49/); release: not pinned; syntax only |
| `identifiers` | `array[Identifier] \| null` | no | `null` | minItems: 1 |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact place expression visible in the snapshot. Preserve the displayed wording here; omit it when the place is inferred from structure or context rather than transcribed.

**Examples**

```json
"Global"
```

```json
"Kenya"
```

```json
"Sub-Saharan Africa"
```

```json
"Latin America"
```


##### `name`

**Definition**

Preferred normalized name for the place represented by `source_text` or by an authoritative identifier. This may standardize spelling or abbreviations and need not appear verbatim in the snapshot.

**Examples**

```json
"Kenya"
```

```json
"Sub-Saharan Africa"
```

```json
"Philippines"
```


##### `iso3_code`

**Definition**

ISO 3166-1 alpha-3 code for a country or area. Do not use World Bank aggregate or region codes.

**Examples**

```json
"KEN"
```

```json
"PHL"
```


##### `subdivision_code`

**Definition**

ISO 3166-2 subdivision code.

**Examples**

```json
"US-CA"
```


##### `m49_code`

**Definition**

UN M49 statistical-area code.

**Examples**

```json
"002"
```

```json
"202"
```


##### `identifiers`

**Definition**

Other authoritative identifiers.

**Examples**

```json
[
  {
    "scheme": "ISO 3166-1 alpha-3",
    "value": "KEN"
  }
]
```


### PresentationRole

Identify how a dimension organizes a table.

`row`, `column`

### Project

Represent project, program, operation, or initiative context.

- At least one non-null value is required: name, identifiers, components.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `name` | `string \| null` | no | `null` | minLength: 1; pattern: \S | [https://schema.org/name](https://schema.org/name) (exact) |
| `identifiers` | `array[Identifier] \| null` | no | `null` | minItems: 1 | [https://schema.org/identifier](https://schema.org/identifier) (standard_broader) |
| `components` | `array[EntityReference] \| null` | no | `null` | minItems: 1 | [https://schema.org/hasPart](https://schema.org/hasPart) (related_structural) |

#### Field definitions and examples

##### `name`

**Definition**

The project, program, operation, or initiative associated with the snapshot.

**Examples**

```json
"Niger - COVID-19 Emergency Response Project"
```

```json
"Jordan Health Sector Reform Project"
```

```json
"Lebanon - Health Resilience Project"
```


##### `identifiers`

**Definition**

The formal identifier assigned to the associated project or operation.

**Examples**

```json
[
  {
    "value": "P171254"
  }
]
```

```json
[
  {
    "value": "P178944"
  }
]
```


##### `components`

**Definition**

The project component, workstream, or results area represented by the snapshot.

**Examples**

```json
[
  {
    "name": "Component 3: Project management"
  }
]
```

```json
[
  {
    "name": "Results Area 1"
  }
]
```


### Provenance

Separate derivation sources from credited agents.

- At least one non-null value is required: sources, attributions.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `sources` | `array[EntityReference] \| null` | no | `null` | minItems: 1 | [http://www.w3.org/ns/prov#wasDerivedFrom](http://www.w3.org/ns/prov#wasDerivedFrom) (related_structural)<br>[http://purl.org/dc/terms/source](http://purl.org/dc/terms/source) (close) |
| `attributions` | `array[Attribution] \| null` | no | `null` | minItems: 1 | [http://www.w3.org/ns/prov#wasAttributedTo](http://www.w3.org/ns/prov#wasAttributedTo) (related_structural) |

#### Field definitions and examples

##### `sources`

**Definition**

Represented-data derivation sources.

**Examples**

```json
[
  {
    "name": "World Development Indicators"
  }
]
```

```json
[
  {
    "name": "DHS"
  }
]
```

```json
[
  {
    "name": "UNHCR Registration Data"
  }
]
```

```json
[
  {
    "name": "National Census"
  }
]
```


##### `attributions`

**Definition**

Agents explicitly credited for the snapshot artifact; include a role when it is explicit.

**Examples**

```json
[
  {
    "name": "Map Design Unit",
    "role": {
      "source_text": "Map maker"
    }
  }
]
```


### ReportingIntervalTerm

Represent a known or source-only reporting interval.

- At least one non-null value is required: source_text, normalized_value.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `normalized_value` | `ReportingIntervalValue \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact text visible in the snapshot that explicitly states the reporting interval.

**Examples**

```json
"Annual"
```

```json
"Monthly"
```

```json
"Quarterly"
```

```json
"Daily"
```


##### `normalized_value`

**Definition**

Approved normalized reporting interval.

**Examples**

```json
"annual"
```

```json
"monthly"
```

```json
"quarterly"
```


### ReportingIntervalValue

Enumerate approved normalized reporting intervals.

`hourly`, `daily`, `weekly`, `monthly`, `quarterly`, `semiannual`, `annual`

### StatisticalFormTerm

Represent a known or source-only statistical form.

- At least one non-null value is required: source_text, normalized_value.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `normalized_value` | `StatisticalFormValue \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact text visible in the snapshot that explicitly expresses the mathematical or statistical form of the values, such as count, percent of total, growth rate, confidence interval, index, sum, or mean. When surrounding source wording supports a form, preserve that wording here. A `%` that specifies the values' measurement scale belongs in the variable's `unit`; a `%` that belongs only to an expression such as `95% CI` is part of the statistical-form wording and is not a percent unit.

**Examples**

```json
"Count"
```

```json
"Percent of total"
```

```json
"Growth rate"
```

```json
"95% CI"
```

```json
"Index"
```

```json
"Average"
```


##### `normalized_value`

**Definition**

Approved mathematical or statistical form of the values. Prefer explicit source terminology. Use `percentage` for a percentage, share, or proportion per hundred; `rate` for a quantity presented as a rate relative to a base, including incidence, growth, interest, or tariff rates; and `change` for a difference, movement, or return. Do not select a form solely because the unit is `%`.

**Examples**

```json
"count"
```

```json
"percentage"
```

```json
"rate"
```

```json
"change"
```

```json
"confidence_interval"
```

```json
"arithmetic_mean"
```


### StatisticalFormValue

Enumerate approved normalized statistical forms.

`observed_value`, `count`, `arithmetic_mean`, `geometric_mean`, `weighted_mean`, `weighted_value`, `median`, `sum`, `weighted_sum`, `minimum`, `maximum`, `range`, `interquartile_range`, `variance`, `standard_deviation`, `standard_error`, `mean_absolute_deviation`, `median_absolute_deviation`, `skewness`, `kurtosis`, `lower_bound`, `upper_bound`, `score`, `rank`, `index`, `rate`, `harmonic_mean`, `trimmed_mean`, `mode`, `coefficient_of_variation`, `valid_cases`, `invalid_cases`, `percentage_of_valid_cases`, `percentage_of_invalid_cases`, `quartile`, `quintile`, `decile`, `percentile`, `ratio`, `proportion`, `percentage`, `confidence_interval`, `coefficient`, `p_value`, `change`

### TemporalCoverage

Group represented-data time and reporting interval.

- At least one non-null value is required: period, reporting_interval.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `period` | `TemporalExpression \| null` | no | `null` |  | [https://schema.org/temporalCoverage](https://schema.org/temporalCoverage) (exact)<br>[http://purl.org/dc/terms/temporal](http://purl.org/dc/terms/temporal) (close) |
| `reporting_interval` | `ReportingIntervalTerm \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `period`

**Definition**

The period or date range represented by the data.

This field describes **when the represented data apply**. It does not describe when the snapshot artifact or parent document was created, prepared, issued, published, revised, or retrieved. When an explicit artifact date appears only as part of a footer or provenance statement, preserve the complete statement in `interpretive_notes` rather than treating the date as `temporal_coverage.period`.

**Examples**

```json
{
  "end": "2020",
  "precision": "year",
  "relation": "interval",
  "source_text": "2015–2020",
  "start": "2015"
}
```

```json
{
  "source_text": "FY2023"
}
```

```json
{
  "precision": "month",
  "relation": "point",
  "source_text": "January 2024",
  "start": "2024-01"
}
```


##### `reporting_interval`

**Definition**

The interval between successive time points represented by the data, such as hourly, daily, monthly, quarterly, or annual. This describes the spacing of the represented data, not the document's publication schedule or the overall period covered.

**Examples**

```json
{
  "normalized_value": "annual",
  "source_text": "Annual"
}
```

```json
{
  "normalized_value": "monthly",
  "source_text": "Monthly"
}
```

```json
{
  "normalized_value": "quarterly",
  "source_text": "Quarterly"
}
```

```json
{
  "normalized_value": "daily",
  "source_text": "Daily"
}
```


### TemporalExpression

Represent source-visible time with optional normalized bounds.

- At least one of source_text, start, or end must be non-null.

- Normalized bounds require relation and precision; source-only expressions omit both.

- point requires start only; interval requires both bounds; open_ended_interval requires exactly one bound.

- Bounds must match the declared precision. Python additionally validates calendar dates and chronological ordering.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `start` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `end` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `relation` | `TemporalRelation \| null` | no | `null` |  |  |
| `precision` | `TemporalPrecision \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact complete time expression visible in the snapshot. Omit it when normalized bounds are inferred from separate labels or structure rather than transcribed as one expression.

**Examples**

```json
"2015–2020"
```

```json
"FY2023"
```

```json
"January 2024"
```


##### `start`

**Definition**

Normalized start.

**Examples**

```json
"2015"
```

```json
"2024-01"
```

```json
"2024-01-01T12:00:00.1Z"
```


##### `end`

**Definition**

Normalized end.

**Examples**

```json
"2020"
```

```json
"2024-03"
```


##### `relation`

**Definition**

Relationship between normalized bounds. `point` represents a single represented-data time point and requires `start` only. `interval` represents a bounded period and requires `start` and `end`. `open_ended_interval` represents a period for which the snapshot explicitly supports only one temporal boundary. Use `start` for expressions such as “since 2015” and `end` for expressions such as “through 2020.” Do not use `open_ended_interval` merely because extraction failed to identify the other boundary.

**Examples**

```json
"interval"
```

```json
"point"
```

```json
"open_ended_interval"
```


##### `precision`

**Definition**

Precision of normalized bounds.

**Examples**

```json
"year"
```

```json
"month"
```

```json
"day"
```

```json
"datetime"
```


### TemporalPrecision

Describe the precision of normalized temporal bounds.

`year`, `month`, `day`, `datetime`

### TemporalRelation

Describe how normalized temporal bounds form an expression.

`point`, `interval`, `open_ended_interval`

### Unit

Represent a displayed unit and its optional normalized qualifiers.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string` | yes | — | minLength: 1; pattern: \S |  |
| `code` | `string \| null` | no | `null` | pattern: ^[A-Z0-9]{1,3}$ | [UNECE Recommendation 20](https://unece.org/trade/uncefact/cl-recommendations); release: not pinned; syntax only |
| `multiplier_exponent` | `integer \| null` | no | `null` |  | [SDMX CL_UNIT_MULT](https://registry.sdmx.org/items/codelist.html); release: 1.1 |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact complete text or symbol visible in the snapshot that states the unit or scale in which the variable's quantitative values are expressed, such as `%`, people, kilometers, `US$ millions`, or `US$000`. Preserve the complete measurement expression, excluding the variable name and annotations that do not specify the values' scale. For example, the `%` in `95% CI` states a confidence level and is not a percent unit. When the expression includes one supported applicable currency, repeat it in `currency`; when it combines multiple currencies or no single currency is supported, preserve the expression here and leave `currency` unset. Record a supported magnitude in `multiplier_exponent`. This intentional repetition preserves source wording while keeping qualifiers queryable. A unit does not determine the statistical form: `%` may accompany a percentage, rate, change, coefficient, or no normalized form.

**Examples**

```json
"%"
```

```json
"People"
```

```json
"Kilometers"
```

```json
"US$ millions"
```

```json
"US$000"
```

```json
"US$m/SDRm"
```


##### `code`

**Definition**

Exact UN/CEFACT Recommendation 20 common code.

**Examples**

```json
"P1"
```

```json
"KMT"
```


##### `multiplier_exponent`

**Definition**

Base-10 SDMX unit-multiplier exponent supported by the displayed scale, such as `3` for thousand or `6` for million.

**Examples**

```json
3
```

```json
6
```

```json
9
```


### Variable

Represent a measured variable and its applicable qualifiers.

- At least one non-null value is required: name, unit, currency, statistical_forms.

- Analytical roles, axis roles, and multi-axis assignments require a non-null variable name.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `name` | `string \| null` | no | `null` | minLength: 1; pattern: \S | [https://schema.org/variableMeasured](https://schema.org/variableMeasured) (close) |
| `unit` | `Unit \| null` | no | `null` |  | [https://schema.org/unitCode](https://schema.org/unitCode) (related_structural) |
| `currency` | `Currency \| null` | no | `null` |  | [https://schema.org/currency](https://schema.org/currency) (close) |
| `analytical_roles` | `array[AnalyticalRole] \| null` | no | `null` | minItems: 1 |  |
| `axis_roles` | `array[AxisRole] \| null` | no | `null` | minItems: 1 |  |
| `multi_axis_assignments` | `array[MultiAxisAssignment] \| null` | no | `null` | minItems: 1 |  |
| `statistical_forms` | `array[StatisticalFormTerm] \| null` | no | `null` | minItems: 1 | [https://schema.org/statType](https://schema.org/statType) (close) |

#### Field definitions and examples

##### `name`

**Definition**

The measured quantity, indicator, metric, or outcome represented by the values. Use a variable for what is measured; use a dimension for categories that classify, group, or organize observations. For example, in a table of total loans by client sector, `Total loans` is a variable while `Corporates`, `Households`, and `Other clients` are categories of a client-sector dimension. Do not use `%`, `Value`, `Unknown`, or another unit or placeholder as the name.

**Examples**

```json
"GDP Growth"
```

```json
"Inflation"
```

```json
"Literacy Rate"
```

```json
"Refugee Population"
```


##### `unit`

**Definition**

The complete displayed unit or scale expression for the variable, such as `%`, people, kilometers, `US$ millions`, or `US$000`. Preserve the complete measurement expression, excluding the variable name and annotations that do not specify the values' scale. When one applicable currency is supported, repeat it in `currency`; when the expression combines multiple currencies or no single currency is supported, leave `currency` unset. Record a supported magnitude in `unit.multiplier_exponent`. The unit does not by itself establish whether values are a percentage, rate, change, coefficient, or another statistical form; the `%` in `95% CI`, for example, is not a percent unit.

**Examples**

```json
{
  "code": "P1",
  "source_text": "Percent"
}
```

```json
{
  "source_text": "USD"
}
```

```json
{
  "source_text": "People"
}
```

```json
{
  "code": "KMT",
  "source_text": "Kilometers"
}
```


##### `currency`

**Definition**

The currency denomination used for monetary values.

**Examples**

```json
{
  "code": "USD",
  "source_text": "USD"
}
```

```json
{
  "code": "EUR",
  "source_text": "EUR"
}
```

```json
{
  "code": "JPY",
  "source_text": "JPY"
}
```


##### `analytical_roles`

**Definition**

Explicit roles in a statistical analysis or analytical table. Use `outcome` for the dependent or response variable, `predictor` for an explanatory or independent variable, `control` for an adjustment covariate, and `instrumental` only for a variable explicitly identified as an instrument. Do not derive these roles merely from row, column, or axis position.

**Examples**

```json
[
  "outcome"
]
```

```json
[
  "predictor"
]
```

```json
[
  "control"
]
```

```json
[
  "instrumental"
]
```


##### `axis_roles`

**Definition**

Ordinary Cartesian axis roles in a figure. Use `x_axis` for a variable encoded on the horizontal axis and `y_axis` for one encoded on the vertical axis. Do not use this field for analytical-table roles or table row and column organization.

**Examples**

```json
[
  "x_axis"
]
```

```json
[
  "y_axis"
]
```


##### `multi_axis_assignments`

**Definition**

Assignments to distinct Cartesian axes in a multi-axis graph. Use this field only when variables are assigned to different axes of the same dimension and the side or outward position distinguishes them. Use `axis_roles` for an ordinary single or shared x- or y-axis. `position_index` is 1 for the axis nearest the plotting area on a given side and increases outward.

**Examples**

```json
[
  {
    "dimension": "y",
    "position": "left",
    "position_index": 1
  }
]
```

```json
[
  {
    "dimension": "y",
    "position": "right",
    "position_index": 1
  }
]
```


##### `statistical_forms`

**Definition**

The mathematical or statistical form of the variable's values. Prefer explicit source terminology. Use `percentage` for a percentage, share, or proportion per hundred; `rate` for a quantity presented as a rate relative to a base, including incidence, growth, interest, or tariff rates; and `change` for a difference, movement, or return. When `%` specifies the scale in which the variable's values are expressed, preserve it in `unit`. Do not create a percent unit when the symbol belongs to a confidence level or significance annotation, or merely appears in a title or note without specifying the variable's measurement scale. Do not select a statistical form from `%` alone.

**Examples**

```json
[
  {
    "normalized_value": "count",
    "source_text": "Count"
  }
]
```

```json
[
  {
    "normalized_value": "percentage",
    "source_text": "Percentage"
  }
]
```

```json
[
  {
    "normalized_value": "rate",
    "source_text": "Rate"
  }
]
```

```json
[
  {
    "normalized_value": "index",
    "source_text": "Index"
  }
]
```

```json
[
  {
    "source_text": "Average"
  }
]
```


### VisualizationTypeTerm

Represent a known or source-only visualization type.

- At least one non-null value is required: source_text, normalized_value.

| Field | Type | Required | Default | Constraints | Standards / code list |
|---|---|---:|---|---|---|
| `source_text` | `string \| null` | no | `null` | minLength: 1; pattern: \S |  |
| `normalized_value` | `VisualizationTypeValue \| null` | no | `null` |  |  |

#### Field definitions and examples

##### `source_text`

**Definition**

Exact text visible in the snapshot that explicitly names the visualization type.

**Examples**

```json
"Bar chart"
```

```json
"Line chart"
```

```json
"Table"
```

```json
"Map"
```

```json
"Heatmap"
```

```json
"Composite figure: line charts and map"
```


##### `normalized_value`

**Definition**

Approved normalized visualization type.

**Examples**

```json
"bar_chart"
```

```json
"table"
```

```json
"composite_figure"
```


### VisualizationTypeValue

Enumerate approved normalized visualization types.

`table`, `bar_chart`, `line_chart`, `area_chart`, `pie_chart`, `donut_chart`, `scatter_plot`, `bubble_chart`, `dot_plot`, `histogram`, `density_plot`, `heatmap`, `box_plot`, `violin_plot`, `error_bar`, `error_band`, `radar_chart`, `treemap`, `map`, `choropleth_map`, `symbol_map`, `network_diagram`, `flow_diagram`, `timeline`, `diagram`, `infographic`, `dashboard`, `composite_figure`, `population_pyramid`, `sankey_diagram`, `flow_map`
