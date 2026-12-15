"""Generate the one-page Power BI dashboard as a Power BI Project (PBIP: TMDL model + PBIR report).

Run:  uv run python analysis/dashboard/powerbi/build_pbip.py
Then open analysis/dashboard/powerbi/NudgeDashboard.pbip in Power BI Desktop
(File > Save as > .pbix to get a single file).

Reads only the small aggregate CSVs in analysis/dashboard/data/ (no customer-level rows). The data folder is written
as an absolute path into the DataFolder parameter (Power Query needs one); re-run this script after moving the repo.
Colours follow the web app's Mocha palette. Money is ₽ (original); margin 20% and SMS cost are assumptions.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data"
NAME = "NudgeDashboard"
REPORT = HERE / f"{NAME}.Report"
MODEL = HERE / f"{NAME}.SemanticModel"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric"
BASE_THEME = "Fluent2-CY26SU11"
NS = uuid.UUID("5d7c1f1e-8f4e-4f43-9a1c-6b2f1c0d9e11")  # stable lineage tags across re-runs

ACCENT, INK, INK2, INK3, BG, CARD, RULE, SOFT, MUTED = (
    "#A4561F", "#2B1D16", "#5E4A3E", "#7A6556", "#F5EDE3", "#FBF6EF", "#DCCBB8", "#E3C39F", "#B9A593")


def tag(*parts: str) -> str:
    return str(uuid.uuid5(NS, "/".join(parts)))


def write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_json(path: Path, obj) -> None:
    write(path, json.dumps(obj, indent=2, ensure_ascii=False) + "\n")


# ---------------------------------------------------------------- semantic model (TMDL)

# table name -> (csv file, [(column, tmdl type, M type)], extra M steps, measures [(name, dax, format)])
TABLES = {
    "Summary": ("agg_experiment_summary.csv",
                [("ate", "double", "number"), ("ate_ci_low", "double", "number"), ("ate_ci_high", "double", "number"),
                 ("conv_t", "double", "number"), ("conv_c", "double", "number"),
                 ("extra_buyers_per_1000", "double", "number"), ("srm_p", "double", "number")],
                "",
                [("Lift (pp)", "MAX(Summary[ate]) * 100", "+0.00\" pp\""),
                 ("Extra buyers per 1,000", "MAX(Summary[extra_buyers_per_1000])", "0"),
                 ("Lift 95% CI", 'FORMAT(MAX(Summary[ate_ci_low]) * 100, "0.00") & "–" & '
                  'FORMAT(MAX(Summary[ate_ci_high]) * 100, "0.00") & " pp"', None)]),
    "Policy": ("agg_policy_recommendation.csv",
               [("sms_cost_level", "string", "text"), ("sms_cost", "double", "number"), ("share", "double", "number"),
                ("profit_test", "double", "number"), ("profit_send_all_test", "double", "number")],
               "",
               [("Recommended share", "SELECTEDVALUE(Policy[share])", "0%"),
                ("Profit at recommended share", "SELECTEDVALUE(Policy[profit_test])", "\"₽\"#,0"),
                ("Profit if everyone is texted", "SELECTEDVALUE(Policy[profit_send_all_test])", "\"₽\"#,0"),
                ("SMS cost", "SELECTEDVALUE(Policy[sms_cost])", "\"₽\"0.00")]),
    "ProfitCurve": ("agg_profit_curve.csv",
                    [("share", "double", "number"), ("profit", "double", "number"), ("strategy", "string", "text"),
                     ("split", "string", "text"), ("margin", "double", "number"),
                     ("sms_cost_level", "string", "text")],
                    # untouched test set only, uplift model vs likely-buyer list, friendly names
                    """    Filtered = Table.SelectRows(Typed, each [split] = "test" and [margin] = 0.2
        and List.Contains({"uplift", "response"}, [strategy])),
    Named = Table.ReplaceValue(Table.ReplaceValue(Filtered, "uplift", "Uplift model", Replacer.ReplaceValue,
        {"strategy"}), "response", "Likely-buyer list", Replacer.ReplaceValue, {"strategy"})""",
                    []),
    "Quadrants": ("agg_quadrant_profiles.csv",
                  [("quadrant", "string", "text"), ("n", "int64", "Int64.Type"), ("share", "double", "number"),
                   ("observed_uplift", "double", "number")],
                  """    Named = Table.AddColumn(Typed, "Customer type", each
        if [quadrant] = "persuadable" then "Persuadables"
        else if [quadrant] = "sure_thing" then "Sure Things" else if [quadrant] = "lost_cause" then "Lost Causes"
        else "Sleeping Dogs", type text)""",
                  [("Observed uplift (pp)", "SUM(Quadrants[observed_uplift]) * 100", "0.0"),
                   ("Customers", "SUM(Quadrants[n])", "#,0")]),
    "AgeLift": ("agg_segments.csv",
                [("segment_var", "string", "text"), ("segment", "string", "text"), ("lift", "double", "number"),
                 ("ci_low", "double", "number"), ("ci_high", "double", "number")],
                """    Named = Table.SelectRows(Typed, each [segment_var] = "age_band" and [segment] <> "unknown")""",
                [("Lift by age (pp)", "SUM(AgeLift[lift]) * 100", "0.0")]),
}
EXTRA_COLUMNS = {"Quadrants": [("Customer type", "string")]}
COLUMN_PROPS = {("ProfitCurve", "share"): ["formatString: 0%"],
                ("Policy", "sms_cost_level"): ["sortByColumn: sms_cost"]}


def table_tmdl(name: str, csv: str, cols, extra: str, measures) -> str:
    out = [f"table {name}", f"\tlineageTag: {tag(name)}", ""]
    for mname, dax, fmt in measures:
        out.append(f"\tmeasure '{mname}' = {dax}")
        if fmt:
            out.append(f"\t\tformatString: {fmt}")
        out += [f"\t\tlineageTag: {tag(name, 'm', mname)}", ""]
    all_cols = [(c, t) for c, t, _ in cols] + EXTRA_COLUMNS.get(name, [])
    for col, typ in all_cols:
        out += [f"\tcolumn '{col}'" if " " in col else f"\tcolumn {col}", f"\t\tdataType: {typ}",
                f"\t\tlineageTag: {tag(name, 'c', col)}", "\t\tsummarizeBy: none", f"\t\tsourceColumn: {col}",
                *[f"\t\t{x}" for x in COLUMN_PROPS.get((name, col), [])], "",
                "\t\tannotation SummarizationSetBy = Automatic", ""]
    types = ", ".join(f'{{"{c}", {"Int64.Type" if m == "Int64.Type" else "type " + m}}}' for c, _, m in cols)
    last = "Named" if extra else "Typed"
    m = [
        "let",
        f'    Source = Csv.Document(File.Contents(DataFolder & "{csv}"), [Delimiter=",", Encoding=65001, '
        "QuoteStyle=QuoteStyle.Csv]),",
        "    Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true]),",
        f"    Kept = Table.SelectColumns(Promoted, {{{', '.join(chr(34) + c + chr(34) for c, _, _ in cols)}}}),",
        f'    Typed = Table.TransformColumnTypes(Kept, {{{types}}}, "en-US"){"," if extra else ""}',
    ]
    if extra:
        m.append(extra)
    m += ["in", f"    {last}"]
    out += [f"\tpartition {name} = m", "\t\tmode: import", "\t\tsource ="]
    out += [f"\t\t\t\t{line}" for line in "\n".join(m).splitlines()]
    out += ["", "\tannotation PBI_ResultType = Table", ""]
    return "\n".join(out)


def build_model() -> None:
    shutil.rmtree(MODEL, ignore_errors=True)
    write_json(MODEL / "definition.pbism", {
        "$schema": f"{SCHEMA}/item/semanticModel/definitionProperties/1.0.0/schema.json",
                                           "version": "4.2", "settings": {}})
    d = MODEL / "definition"
    write(d / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    write(d / "model.tmdl", "\n".join([
        "model Model", "\tculture: en-US", "\tdefaultPowerBIDataSourceVersion: powerBI_V3",
        "\tsourceQueryCulture: en-US", "\tdataAccessOptions", "\t\tlegacyRedirects", "\t\treturnErrorValuesAsNull", "",
        "annotation PBI_QueryOrder = [" + ",".join(f'"{t}"' for t in ["DataFolder", *TABLES]) + "]", "",
        *[f"ref table {t}" for t in TABLES], ""]))
    folder = str(DATA) + "\\"  # Power Query strings have no backslash escapes
    write(d / "expressions.tmdl", "\n".join([
        f'expression DataFolder = "{folder}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]',
        f"\tlineageTag: {tag('DataFolder')}", "", "\tannotation PBI_ResultType = Text", ""]))
    for name, (csv, cols, extra, measures) in TABLES.items():
        write(d / "tables" / f"{name}.tmdl", table_tmdl(name, csv, cols, extra, measures))
    # the SMS-cost slicer (Policy) filters the profit curve
    write(d / "relationships.tmdl", "\n".join([
        f"relationship {tag('rel', 'cost')}", "\tfromColumn: ProfitCurve.sms_cost_level",
        "\ttoColumn: Policy.sms_cost_level", ""]))


# ---------------------------------------------------------------- report (PBIR)

def lit(v: str) -> dict:
    return {"expr": {"Literal": {"Value": v}}}


def color(hex_: str) -> dict:
    return {"solid": {"color": lit(f"'{hex_}'")}}


def col(entity: str, prop: str) -> dict:
    return {"Column": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def measure(entity: str, prop: str) -> dict:
    return {"Measure": {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def series_color(entity: str, prop: str, value: str, hex_: str) -> dict:
    return {"properties": {"fill": color(hex_)},
            "selector": {"data": [{"scopeId": {"Comparison": {"ComparisonKind": 0, "Left": col(entity, prop),
                                                               "Right": {"Literal": {"Value": f"'{value}'"}}}}}]}}


def proj(field: dict, entity: str, prop: str, agg: int | None = None) -> dict:
    if agg is not None:
        field = {"Aggregation": {"Expression": field, "Function": agg}}
        ref = f"Sum({entity}.{prop})"
    else:
        ref = f"{entity}.{prop}"
    return {"field": field, "queryRef": ref, "nativeQueryRef": prop}


def title(text: str) -> dict:
    return {"title": [{"properties": {"show": lit("true"), "text": lit(f"'{text}'"), "fontColor": color(INK),
                                      "fontSize": lit("11D"), "bold": lit("true")}}],
            "background": [{"properties": {"show": lit("true"), "color": color(CARD), "transparency": lit("0D")}}],
            "border": [{"properties": {"show": lit("true"), "color": color(RULE), "radius": lit("12D")}}],
            "dropShadow": [{"properties": {"show": lit("false")}}],
            "subTitle": [{"properties": {"show": lit("false")}}]}


def container(name: str, x, y, w, h, visual: dict, z: int) -> dict:
    return {"$schema": f"{SCHEMA}/item/report/definition/visualContainer/2.15.0/schema.json", "name": name,
            "position": {"x": x, "y": y, "z": z, "width": w, "height": h, "tabOrder": z}, "visual": visual}


def card(name, x, y, w, h, entity, prop, label, z, hot=False):
    return container(name, x, y, w, h, {
        "visualType": "card",
        "query": {"queryState": {"Values": {"projections": [proj(measure(entity, prop), entity, prop)]}}},
        "objects": {"labels": [{"properties": {"color": color("#FFFFFF" if hot else (ACCENT if z == 2 else INK)),
                                               "fontSize": lit("24D"), "fontFamily": lit("'Segoe UI Semibold'"),
                                               "labelDisplayUnits": lit("1D")}}],
                    "categoryLabels": [{"properties": {"show": lit("false")}}]},
        "visualContainerObjects": {**title(label),
                                   "title": [{"properties": {"show": lit("true"), "text": lit(f"'{label}'"),
                                                             "fontColor": color("#FFFFFF" if hot else INK2),
                                                             "fontSize": lit("10D")}}],
                                   "background": [{"properties": {"show": lit("true"),
                                                                  "color": color(ACCENT if hot else CARD),
                                                                  "transparency": lit("0D")}}]},
    }, z)


def build_report() -> None:
    shutil.rmtree(REPORT, ignore_errors=True)
    write_json(REPORT / "definition.pbir", {"$schema": f"{SCHEMA}/item/report/definitionProperties/2.0.0/schema.json",
                                            "version": "4.0",
                                            "datasetReference": {"byPath": {"path": f"../{NAME}.SemanticModel"}}})
    d = REPORT / "definition"
    write_json(d / "version.json", {"$schema": f"{SCHEMA}/item/report/definition/versionMetadata/1.0.0/schema.json",
                                    "version": "2.0.0"})
    write_json(d / "report.json", {
        "$schema": f"{SCHEMA}/item/report/definition/report/3.4.0/schema.json",
        "themeCollection": {
            "baseTheme": {"name": BASE_THEME, "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0",
                                                                        "page": "2.3.0"}, "type": "SharedResources"},
            "customTheme": {"name": "Mocha.json", "reportVersionAtImport": {"visual": "2.4.0", "report": "3.0.0",
                                                                            "page": "2.3.0"},
                            "type": "RegisteredResources"}},
        "resourcePackages": [
            {"name": "SharedResources", "type": "SharedResources",
             "items": [{"name": BASE_THEME, "path": f"BaseThemes/{BASE_THEME}.json", "type": "BaseTheme"}]},
            {"name": "RegisteredResources", "type": "RegisteredResources",
             "items": [{"name": "Mocha.json", "path": "Mocha.json", "type": "CustomTheme"}]}],
        "settings": {"useStylableVisualContainerHeader": True, "exportDataMode": "AllowSummarized"},
    })
    # base theme ships with Power BI Desktop; copy it so the project is self-contained
    install = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "(Get-AppxPackage -Name '*MicrosoftPowerBIDesktop*').InstallLocation"],
                             capture_output=True, text=True).stdout.strip()
    src = Path(install) / "bin/WebView2Resources/minerva/sharedresources/BaseThemes" / f"{BASE_THEME}.json"
    dst = REPORT / "StaticResources/SharedResources/BaseThemes" / f"{BASE_THEME}.json"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(src, dst)
    write_json(REPORT / "StaticResources/RegisteredResources/Mocha.json", {
        "name": "Mocha", "dataColors": [ACCENT, MUTED, INK, SOFT, INK3, "#C98A55", "#6E4A35", "#D9B994"],
        "background": BG, "foreground": INK, "tableAccent": ACCENT, "good": ACCENT, "neutral": MUTED, "bad": INK3,
        "textClasses": {"title": {"fontFace": "Segoe UI Semibold", "color": INK},
                        "label": {"fontFace": "Segoe UI", "color": INK2}},
        "visualStyles": {"page": {"*": {"background": [{"color": {"solid": {"color": BG}}, "transparency": 0}],
                                        "outspace": [{"color": {"solid": {"color": BG}}}]}}},
    })

    page = "overview"
    p = d / "pages" / page
    write_json(d / "pages" / "pages.json", {
        "$schema": f"{SCHEMA}/item/report/definition/pagesMetadata/1.1.0/schema.json",
                                            "pageOrder": [page], "activePageName": page})
    write_json(p / "page.json", {"$schema": f"{SCHEMA}/item/report/definition/page/2.1.0/schema.json", "name": page,
                                 "displayName": "Overview", "displayOption": "FitToPage", "height": 720, "width": 1280,
                                 "objects": {"background": [{"properties": {"color": color(BG),
                                                                            "transparency": lit("0D")}}],
                                             "outspace": [{"properties": {"color": color(BG)}}]}})
    visuals = []
    visuals.append(container("title", 24, 12, 900, 76, {
        "visualType": "textbox",
        "objects": {"general": [{"properties": {"paragraphs": [
            {"textRuns": [{"value": "Who Needs the Nudge?  ", "textStyle": {"fontWeight": "bold", "fontSize": "20pt",
                                                                            "color": INK}},
                          {"value": "Promo SMS targeting with uplift modeling", "textStyle": {"fontSize": "14pt",
                                                                                             "color": ACCENT}}]},
            {"textRuns": [{"value": "Real randomized experiment, 200,039 grocery customers (X5 RetailHero). Profit per "
                                    "100k customers on the untouched test set, ₽ (original); margin 20% and SMS cost "
                                    "are assumptions.", "textStyle": {"fontSize": "10pt", "color": INK3}}]}]}}]},
    }, 1))
    visuals.append(container("costSlicer", 1000, 12, 256, 84, {
        "visualType": "slicer",
        "query": {"queryState": {"Values": {"projections": [proj(col("Policy", "sms_cost_level"), "Policy",
                                                                 "sms_cost_level")]}}},
        "objects": {
            "data": [{"properties": {"mode": lit("'Basic'")}}],
            "selection": [{"properties": {"strictSingleSelect": lit("true")}}],
            "general": [{"properties": {"orientation": lit("1D"), "filter": {"filter": {
                "Version": 2, "From": [{"Name": "p", "Entity": "Policy", "Type": 0}],
                "Where": [{"Condition": {"In": {"Expressions": [
                    {"Column": {"Expression": {"SourceRef": {"Source": "p"}}, "Property": "sms_cost_level"}}],
                    "Values": [[{"Literal": {"Value": "'mid'"}}]]}}}]}}}}],
            "header": [{"properties": {"show": lit("true"), "text": lit("'SMS cost per message'"),
                                       "fontColor": color(INK2)}}],
            "items": [{"properties": {"fontColor": color(INK), "background": color(CARD)}}]},
        "visualContainerObjects": {"background": [{"properties": {"show": lit("false")}}]},
    }, 2))
    cw, gap, x0 = 236, 13, 24
    cards = [("Summary", "Lift (pp)", "Lift from the SMS", True),
             ("Summary", "Extra buyers per 1,000", "Extra buyers per 1,000 texts", False),
             ("Policy", "Recommended share", "Share to message (chosen on CV)", False),
             ("Policy", "Profit at recommended share", "Profit, recommended share", False),
             ("Policy", "Profit if everyone is texted", "Profit if everyone is texted", False)]
    for i, (ent, prop, label, hot) in enumerate(cards):
        visuals.append(card(f"card{i}", x0 + i * (cw + gap), 104, cw, 96, ent, prop, label, 10 + i, hot))
    visuals.append(container("profitCurve", 24, 216, 760, 488, {
        "visualType": "lineChart",
        "query": {"queryState": {
            "Category": {"projections": [proj(col("ProfitCurve", "share"), "ProfitCurve", "share")]},
            "Series": {"projections": [proj(col("ProfitCurve", "strategy"), "ProfitCurve", "strategy")]},
            "Y": {"projections": [proj(col("ProfitCurve", "profit"), "ProfitCurve", "profit", agg=0)]}},
            "sortDefinition": {"sort": [{"field": col("ProfitCurve", "share"), "direction": "Ascending"}]}},
        "objects": {
            "categoryAxis": [{"properties": {"axisType": lit("'Scalar'"), "showAxisTitle": lit("true"),
                                             "titleText": lit("'Share of customers messaged'"),
                                             "labelColor": color(INK3)}}],
            "valueAxis": [{"properties": {"showAxisTitle": lit("true"), "titleText": lit("'Incremental profit, ₽'"),
                                          "labelColor": color(INK3), "gridlineColor": color("#E8DCCD")}}],
            "legend": [{"properties": {"show": lit("true"), "position": lit("'Top'"), "labelColor": color(INK2)}}],
            "lineStyles": [{"properties": {"strokeWidth": lit("3L")}}],
            "dataPoint": [series_color("ProfitCurve", "strategy", "Uplift model", ACCENT),
                          series_color("ProfitCurve", "strategy", "Likely-buyer list", MUTED)]},
        "visualContainerObjects": title("Profit by share of customers messaged (test set)"),
    }, 20))
    visuals.append(container("quadrants", 800, 216, 456, 236, {
        "visualType": "clusteredBarChart",
        "query": {"queryState": {
            "Category": {"projections": [proj(col("Quadrants", "Customer type"), "Quadrants", "Customer type")]},
            "Y": {"projections": [proj(measure("Quadrants", "Observed uplift (pp)"), "Quadrants",
                                       "Observed uplift (pp)")]}},
            "sortDefinition": {"sort": [{"field": measure("Quadrants", "Observed uplift (pp)"),
                                         "direction": "Descending"}]}},
        "objects": {"dataPoint": [{"properties": {"fill": color(ACCENT)}}],
                    "labels": [{"properties": {"show": lit("true"), "color": color(INK)}}],
                    "valueAxis": [{"properties": {"show": lit("false")}}]},
        "visualContainerObjects": title("Observed uplift by customer type (pp)"),
    }, 21))
    visuals.append(container("ageLift", 800, 468, 456, 236, {
        "visualType": "clusteredColumnChart",
        "query": {"queryState": {
            "Category": {"projections": [proj(col("AgeLift", "segment"), "AgeLift", "segment")]},
            "Y": {"projections": [proj(measure("AgeLift", "Lift by age (pp)"), "AgeLift", "Lift by age (pp)")]}},
            "sortDefinition": {"sort": [{"field": col("AgeLift", "segment"), "direction": "Ascending"}]}},
        "objects": {"dataPoint": [{"properties": {"fill": color(ACCENT)}}],
                    "labels": [{"properties": {"show": lit("true"), "color": color(INK)}}],
                    "valueAxis": [{"properties": {"show": lit("false")}}]},
        "visualContainerObjects": title("Lift by age band (pp): older customers respond most"),
    }, 22))
    for v in visuals:
        write_json(p / "visuals" / v["name"] / "visual.json", v)


def main() -> None:
    build_model()
    build_report()
    write_json(HERE / f"{NAME}.pbip", {"$schema": f"{SCHEMA}/pbip/pbipProperties/1.0.0/schema.json",
                                      "version": "1.0", "artifacts": [{"report": {"path": f"{NAME}.Report"}}],
                                      "settings": {"enableAutoRecovery": True}})
    write(HERE / ".gitignore", "**/.pbi/localSettings.json\n**/.pbi/cache.abf\n")
    print("wrote", HERE / f"{NAME}.pbip")


if __name__ == "__main__":
    main()
