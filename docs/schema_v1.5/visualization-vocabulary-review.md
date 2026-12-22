# Visualization vocabulary review for v1.5

The expanded review recommends retaining all 28 v1.4 visualization codes
and adding four. The current v1.5 draft includes `population_pyramid`,
`sankey_diagram`, and `flow_map`. This review recommends `density_map` as
the fourth addition, for 32 codes if adopted. The `visualization_types`
field stays optional and repeatable. Each entry can carry a normalized
code and exact source wording when available.
[Current vocabulary](visualization-vocabulary.md)

## How the shortlist was developed

1. **Build a candidate list.** Start with the 28 v1.4 codes and all 77
   entries in the taxonomy appended to Olivier's feedback. Add distinct,
   named forms from the Vega-Lite gallery and the statistical, chart, and
   cartographic references below. Group synonyms such as “doughnut” and
   “donut,” and group examples that differ only in formatting or
   interaction. Use NISO and SKOS for vocabulary design.
   [Vega-Lite marks](https://vega.github.io/vega-lite/docs/mark.html) ·
   [Vega-Lite examples](https://vega.github.io/vega-lite/examples/)
2. **Set the granularity.** Add a code when the form has a recognizable
   visual rule and the distinction would help someone retrieve or reuse the
   snapshot. Use `bar_chart` for variations in the orientation, grouping, or
   stacking of ordinary bars. Use `table` for statistical tables,
   cross-tabulations, and time-series tables. Use one specific code per
   identifiable form and repeat the field for distinct forms in a composite.
3. **Search the saved results.** After expanding the list, rerun the text
   screen on the `visible_text_label` and `short_description` fields of
   2,048 GPT-4o-mini characterization results across PRWP (929), Refugee
   (499), and UNHCR (620). Also search the observed values and descriptions
   from schema discovery for 210 snapshots. Use names, aliases, and visual
   clues such as age and sex distributions for population pyramids and
   heat maps or school concentrations for density maps. The two sources
   can contain the same snapshot.
   [Characterization prompt](../../notebooks/characterization/snapshot_to_shortdesc/system_message.md) ·
   [Discovery workflow](../../notebooks/schema_discovery/README.md)
4. **Check selected images and nearby forms.** The descriptions emphasize
   what the data report. A description of age and sex distributions led
   to both a population pyramid and grouped bar charts. A record described
   as a “flow chart” contained a Sankey diagram. Check the actual encoding
   for candidates that could change the shortlist.
   [Grouped bar example](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/lebanonhealthaccessandutilisationsurvey2017unhcr_figure_001.png) ·
   [Repatriation composite](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/rbsa_population_data_analysis_may_2023_figure_003.png)

The corpus is a sample of institutional PDFs. Text hits are leads, and search
misses leave a candidate's coverage unknown. The image checks establish
examples and classification boundaries within the sample.

## References for terminology and vocabulary maintenance

- **Statistical publications.** UNECE provides guidance on presenting tables,
  charts, and maps in official statistics. The UK Office for National
  Statistics describes population pyramids as displays of distributions by
  age and sex. [UNECE guide to presenting statistics](https://unece.org/info/Statistics/pub/21887) ·
  [ONS population pyramid guidance](https://service-manual.ons.gov.uk/data-visualisation/chart-types/population-pyramid)
- **Chart terminology.** The Financial Times visual vocabulary illustrates
  common forms, including Sankey diagrams, organized by the relationships
  displayed. Claus Wilke's directory provides examples of conventional
  plots and variants such as grouped and stacked bars.
  [Financial Times Visual Vocabulary](https://github.com/Financial-Times/chart-doctor/blob/main/visual-vocabulary/Visual-vocabulary-en.pdf) ·
  [Wilke's directory of visualizations](https://clauswilke.com/dataviz/directory-of-visualizations.html)
- **Cartographic terminology.** The ArcGIS Pro documentation distinguishes
  continuous geographic heat maps from dot density, graduated colors, and
  proportional symbols. Jenny and colleagues describe origin–destination
  flow maps whose links represent movement between places.
  [ArcGIS Pro symbology](https://doc.esri.com/en/arcgis-pro/latest/help/mapping/layer-properties/symbolize-feature-layers.html) ·
  [Jenny et al., flow map design principles](https://doi.org/10.1080/15230406.2016.1262280)
- **Vocabulary maintenance.** NISO Z39.19 provides guidance on developing,
  testing, and maintaining controlled vocabularies. W3C SKOS defines a model
  for representing concepts, preferred and alternative labels, and broader
  and narrower relationships.
  [NISO Z39.19](https://www.niso.org/publications/ansiniso-z3919-2005-r2010) ·
  [W3C SKOS Reference](https://www.w3.org/TR/skos-reference/)

Use these references to define and compare candidate terms. Admission to the
Data Snapshot vocabulary depends on the visual distinction and the retrieval
or reuse it supports.

## Recommended shortlist

| Decision | Candidate | Reason |
| --- | --- | --- |
| Retain v1.5 addition | `population_pyramid` | Mirrored bars compare age distributions for two groups and support retrieval of demographic profiles. [Colombia example](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/boletin_de_evidencia_1_vf_20230905_figure_002.png) |
| Retain v1.5 addition | `sankey_diagram` | Band widths show the quantities moving between nodes and support retrieval of quantified flows. [Repatriation composite](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/rbsa_population_data_analysis_may_2023_figure_003.png) |
| Retain v1.5 addition | `flow_map` | Lines or arrows show movement between geographic locations and support retrieval by route or origin–destination pattern. [Land and sea crossings example](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/57696_figure_000.png) |
| Recommend adding | `density_map` | A continuous color surface encodes spatial concentration, which supports retrieval of hotspot maps. Compare a Sudan schools map with a Türkiye map that shades administrative areas and a Yemen map that uses sized circles. The latter two fit `choropleth_map` and `symbol_map`, respectively. [Sudan density map](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/refugee/054_Sudan-Basic-Education-Emergency-Support-Project_figure_003.png) · [Türkiye choropleth](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/3rp-2018-progress-report-jan-june-2018_figure_005.png) · [Yemen symbol map](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/unhcr/20200715_cimp_thematic_03_dwellings_figure_001.png) |

## Disposition of forms from the expanded references

This table covers forms that surfaced in the reference scan beyond the
original feedback or that needed another comparison during shortlisting.
The full crosswalk below accounts for the 77 feedback entries.

| Candidate forms | Disposition and evidence |
| --- | --- |
| Grouped, stacked, normalized, diverging, and oriented bars; stacked area; multi-series, step, and smoothed lines | Use `bar_chart`, `area_chart`, or `line_chart` as appropriate. The search surfaced ordinary grouped bars and multi-series lines. The variant usually describes the arrangement of the same marks. |
| Small multiples, charts with a secondary axis, and layered charts | Record the visible forms. Use `composite_figure` for distinct panels or components. |
| Strip, beeswarm, jittered dot, and lollipop plots | Use `dot_plot` when dots encode positions on a common scale. Defer a distinct lollipop code. The screen produced no clear examples of these named forms. |
| Calendar or time-series heatmaps, two-dimensional binned color plots, correlation matrices | Use `heatmap` when the fill encodes values on a grid. Use `table` when printed cells carry the values and shading merely highlights selected entries. [Correlation table example](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/prwp/document_10000660_table_003.png) |
| Kernel density, frequency polygon, cumulative distribution, Lorenz and concentration curves | Keep `density_plot` for estimated densities and `line_chart` for supported curve forms. The screen surfaced a kernel-density figure and a concentration curve with a reference diagonal. Retain the printed type when explicit. [Concentration curve example](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/prwp/document_7368143_figure_000.png) |
| Graded error bars, uncertainty fans, and confidence bands | Use `error_bar` or `error_band` when the visible range shows uncertainty. The reference scan supports these codes at the current granularity. |
| Q–Q plots, connected scatterplots, ridgelines, and hexbin or contour plots | Defer distinct codes. Use a supported broader form where its definition fits, and preserve an explicit type name when printed. The text search yielded no clear examples for these candidates. |
| Slope and bump charts, streamgraphs and horizon charts, mosaic and Marimekko charts | Defer distinct codes. The screen produced no clear examples and the agreed granularity already covers basic line and area forms. |
| Candlesticks, bullet charts, ternary plots, parallel coordinates, chord diagrams, and parallel sets | Defer distinct codes. The reference examples establish recognizable forms, and the text screen yielded no clear corpus examples or retrieval need. |
| Waterfall, funnel, Gantt, waffle, sunburst, pictogram, and icon-array forms | Defer distinct codes. Schedule matches were tables, and icon-related discovery observations described labels on a grid. The screen yielded no verified examples warranting a dedicated code. |
| Bivariate choropleth, graduated and proportional symbols, dot density, locator insets | Use `choropleth_map`, `symbol_map`, or `map` according to the visible encoding. Discovery results identified reference maps with insets. ArcGIS Pro distinguishes these styles at a finer granularity. |
| Cartograms and wind-vector or other vector-field maps | Defer distinct codes. Use `map` when geographic form is evident and retain an explicit type label when available. |
| Decision trees and related branching schematics | Use `diagram` or `flow_diagram` where appropriate and retain the explicit type label. The verified example is distinctive. A dedicated code would help retrieval if decision models become a named use case. [Decision tree example](https://huggingface.co/datasets/ai4data/data-snapshot/blob/main/snapshots/prwp/document_8921763_figure_001.png) |

## Crosswalk to the full feedback

Olivier asked for a suggested vocabulary for the repeatable visualization field.
The 77 entries and the proposal for separate artifact family, type, and
presentation fields came from the ChatGPT exchange appended to the email.
The IDs below identify entries in that exchange. v1.5 uses one repeatable field
with existing general codes and an exact source label when available.

| Original IDs | Suggested forms | Recommended v1.5 disposition |
| --- | --- | --- |
| CH01–CH05 | Vertical, horizontal, stacked, 100% stacked, grouped bars | Use `bar_chart`. |
| CH06–CH08 | Line, area, stacked area | Use `line_chart` or `area_chart`. |
| CH09–CH15 | Pie, doughnut, scatter, bubble, histogram, box, violin | Use `pie_chart`, `donut_chart`, `scatter_plot`, `bubble_chart`, `histogram`, `box_plot`, or `violin_plot`. |
| CH16–CH18 | Population pyramid, Sankey or flow diagram, treemap | Add `population_pyramid` and `sankey_diagram`. Use `flow_diagram` for a flow without quantity-encoding bands and `treemap` for nested rectangles. |
| CH19, CH23–CH25 | Waterfall, lollipop, funnel, Gantt | Retain as candidates. |
| CH20–CH22 | Radar, heatmap, dot plot | Use `radar_chart`, `heatmap`, or `dot_plot`. |
| CH26, CH99 | Combination chart, other chart | Record identifiable forms in a combination chart and add `composite_figure` for distinct components. For an unfamiliar chart, retain the exact type name if printed, or leave the field unset if the form is unclear. |
| MP01–MP03, MP12 | Choropleth, proportional or graduated symbol, dot density, point locations | Use `choropleth_map` for shaded areas and `symbol_map` for point symbols, including dot density at the current granularity. |
| MP04 | Geographic heatmap | Recommend `density_map` for a continuous geographic density surface. Use `symbol_map` where individual symbols encode the quantity and `choropleth_map` where shaded areas encode it. |
| MP05–MP06, MP09, MP99 | Administrative or reference, other thematic, locator or inset, other map | Use the specific encoding where supported and `map` for a general map. |
| MP07–MP08 | Flow or migration, cartogram | Add `flow_map`. Retain cartogram as a candidate. |
| MP10–MP11 | Route or network, aerial or satellite imagery | Use `flow_map` for movement, and `map` for geographic routes or network infrastructure. For imagery, classify the visible data encoding when supported. |
| TB01–TB09, TB99 | Statistical, cross-tabulation, summary, ranking, time-series, comparison, matrix, schedule, data dictionary, other table | Use `table`. |
| DG01, DG07 | Process flowchart, cycle diagram | Use `flow_diagram` for connected process steps. |
| DG02–DG03, DG05–DG06, DG09–DG12, DG99 | Organization chart, conceptual model, Venn, hierarchy, decision tree, results framework, architecture, causal diagram, other diagram | Use `diagram` for general schematics, `flow_diagram` for branching processes, and `table` for tabular frameworks. Retain Venn diagrams and decision trees as candidates for distinct codes. |
| DG04, DG08 | Network diagram, timeline | Use `network_diagram` or `timeline`. |
| PI01–PI03, PI05–PI06, PI99 | Pictogram, icon array, picture chart, word cloud, symbol-based comparison, other pictorial visualization | Use a supported encoding when identifiable and retain exact source wording when available. Keep pictograms, icon arrays, and word clouds as candidates. |
| PI04 | Infographic | Use `infographic` and record identifiable component forms. |
| OT01–OT06, OT99 | Photograph, illustration, screenshot, formula, notation, decoration, other artifact | For artifacts within scope, classify any supported visualization shown. A medium, formula, or decorative element alone supplies no visualization code. |
