"""Write a Tableau workbook from Python.

A .twbx file is a zip holding an XML description of the sheets plus the data. This
module covers only what the dashboards here need: bars, lines, areas, points, heatmaps,
big numbers, sorting, top-N, tooltips, a color theme, buttons between dashboards, and
parameters (one chosen value, such as a store) that a drop-down or a click can change.

A field is written as "how:column", for example "sum:revenue", "none:store_name"
or "calc:Shelf availability". "calc" means a calculated number from add_source(). A
calculated text or true/false field is written "none:Its name".
"""

import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.sax.saxutils import escape, quoteattr

HOW = {  # how: (Tableau's name for it, prefix, discrete or continuous)
    "none": ("None", "none", "nk"), "date": ("None", "none", "qk"),
    "month": ("Month-Trunc", "tmn", "qk"), "sum": ("Sum", "sum", "qk"),
    "avg": ("Avg", "avg", "qk"), "median": ("Median", "med", "qk"),
    "min": ("Min", "min", "qk"), "max": ("Max", "max", "qk"), "calc": ("User", "usr", "qk"),
}
# Tableau refuses newer tags, such as simple-id and computed-sort, unless they are listed.
FORMAT_FEATURES = ["BasicButtonObject", "BasicButtonObjectTextSupport", "NavigationAction", "ParameterAction",
                   "ParameterActionClearSelection", "SetMembershipControl", "SheetIdentifierTracking",
                   "SortTagCleanup", "WindowsPersistSimpleIdentifiers"]
HEADER, BUTTONS, GAP = 66, 32, 5  # heights of the two top rows and half the space between cards, in pixels
STRONG, PLAIN = "Tableau Semibold", "Tableau Regular"


@dataclass
class Theme:
    page: str         # behind the cards
    card: str
    header: str       # the band at the top
    header_text: str
    header_muted: str
    ink: str          # titles and numbers
    muted: str        # axis labels and small print
    grid: str
    accent: str       # marks that have no color field
    faded: str        # marks that are not the chosen one


def tag(name, _body="", /, **attributes):
    text = "".join(f" {k.replace('__', '-')}={quoteattr(str(v))}" for k, v in attributes.items())
    return f"<{name}{text}>{_body}</{name}>" if _body else f"<{name}{text} />"


def text_run(words, size, color, font=PLAIN):
    words = escape(words).replace("\n", "&#10;")
    return tag("run", words, fontcolor=color, fontname=font, fontsize=size)


def rule(element, *formats):
    """A style rule. Each format is (attribute, value) or (attribute, value, {more attributes})."""
    return tag("style-rule", "".join(tag("format", attr=f[0], value=f[1], **(f[2] if len(f) > 2 else {}))
                                     for f in formats), element=element)


def zone_style(**formats):
    values = {"border-style": "none", "border-width": 0, "margin": 0, "padding": 0}
    values |= {name.replace("_", "-"): value for name, value in formats.items()}
    return tag("zone-style", "".join(tag("format", attr=k, value=v) for k, v in values.items()))


def panel(edge, *strips):
    """Where Tableau puts its editing panels around a sheet. Each strip is (size, panel names)."""
    return tag("edge", "".join(tag("strip", "".join(tag("card", type=name) for name in names), size=size)
                               for size, names in strips), name=edge)


# Every sheet must say where its panels go. This is Tableau's usual layout.
EDITOR_PANELS = tag("cards", panel("left", (160, ["pages", "filters", "marks"]))
                    + panel("top", (2147483647, ["columns"]), (2147483647, ["rows"]), (31, ["title"])))


def unique_id(name):
    return "{" + str(uuid.uuid5(uuid.NAMESPACE_DNS, name)).upper() + "}"


def simple_id(name):
    return tag("simple-id", uuid=unique_id(name))


@dataclass
class Note:
    """A card that holds text instead of a chart."""
    title: str
    words: str


class Parameter:
    """One value the reader can change. Calculations refer to it as [Parameters].[name]."""

    def __init__(self, name, values, default):
        self.name, self.values, self.default = name, values, default
        self.kind = "integer" if isinstance(default, int) else "string"

    def write(self, value):
        return str(value) if self.kind == "integer" else f'"{value}"'

    def xml(self):
        body = tag("calculation", formula=self.write(self.default), **{"class": "tableau"})
        body += tag("members", "".join(tag("member", value=self.write(v)) for v in self.values))
        more = {"default-format": "n0"} if self.kind == "integer" else {}
        return tag("column", body, caption=self.name, datatype=self.kind, name=f"[{self.name}]",
                   role="measure", type="quantitative" if self.kind == "integer" else "nominal",
                   value=self.write(self.default), **{"param-domain-type": "list"}, **more)


class Source:
    def __init__(self, table, caption, columns, calculations, formats):
        self.table, self.caption = table, caption
        self.name = f"federated.{uuid.uuid5(uuid.NAMESPACE_DNS, table).hex[:28]}"
        self.columns = columns  # column -> string, integer, real, date, datetime, boolean
        # name -> formula, or (kind, formula) for a calculated text or true/false field
        self.calculations = {name: value if isinstance(value, tuple) else ("real", value)
                             for name, value in calculations.items()}
        self.formats = formats  # column or calculation -> Tableau number format
        self.palettes = {}      # field -> {value: shade}; Tableau keeps these with the data

    def column(self, name):
        if name in self.calculations:
            kind, formula = self.calculations[name]
            for other in self.calculations:
                formula = formula.replace(f"[{other}]", f"[{self.key(other)}]")
            number = kind == "real"
            return tag("column", tag("calculation", formula=formula, **{"class": "tableau"}), caption=name,
                       datatype=kind, name=f"[{self.key(name)}]", role="measure" if number else "dimension",
                       type="quantitative" if number else "nominal", **self.format(name))
        kind = self.columns[name]
        measure = kind in ("integer", "real")
        return tag("column", caption=self.words(name), datatype=kind,
                   name=f"[{name}]", role="measure" if measure else "dimension",
                   type="quantitative" if measure else "ordinal" if "date" in kind else "nominal",
                   **self.format(name))

    def words(self, name):
        return name if name in self.calculations else name.replace("_", " ").capitalize()

    def format(self, name):
        return {"default-format": self.formats[name]} if name in self.formats else {}

    def key(self, name):
        if name not in self.calculations:
            return name
        return "Calculation_" + str(list(self.calculations).index(name) + 1).zfill(4)

    def pill(self, field):
        how, name = field.split(":", 1)
        _, prefix, suffix = HOW[how]
        return f"[{prefix}:{self.key(name)}:{suffix}]"

    def full(self, field):
        return f"[{self.name}].{self.pill(field)}"

    def instance(self, field):
        how, name = field.split(":", 1)
        derivation, _, suffix = HOW[how]
        return tag("column-instance", column=f"[{self.key(name)}]", derivation=derivation,
                   name=self.pill(field), pivot="key",
                   type="nominal" if suffix == "nk" else "quantitative")

    def names_used(self, fields):
        """The columns and calculations behind some fields, including those inside calculations."""
        found, waiting = set(), [field.split(":", 1)[1] for field in fields]
        while waiting:
            name = waiting.pop()
            if name not in found:
                found.add(name)
                formula = self.calculations.get(name, ("", ""))[1]
                formula = re.sub(r"\[Parameters\]\.\[[^]]+\]", "", formula)
                waiting += [inner for inner in re.findall(r"\[([^]]+)\]", formula)]
        return found

    def dependencies(self, fields):
        body = "".join(self.column(n) for n in sorted(self.names_used(fields)))
        body += "".join(self.instance(f) for f in sorted(set(fields)))
        return tag("datasource-dependencies", body, datasource=self.name)

    def parameters_used(self, fields):
        formulas = " ".join(self.calculations.get(n, ("", ""))[1] for n in self.names_used(fields))
        return set(re.findall(r"\[Parameters\]\.\[([^]]+)\]", formulas))

    def xml(self, hyper_path):
        connection = f"hyper.{self.name[-20:]}"
        inner = tag("connection", authentication="auth-none", dbname=hyper_path, schema="public",
                    username="tableau_internal_user", **{"class": "hyper", "default-settings": "yes"})
        named = tag("named-connections", tag("named-connection", inner, caption=Path(hyper_path).stem,
                                             name=connection))
        relation = tag("relation", connection=connection, name=self.table,
                       table=f"[public].[{self.table}]", type="table")
        body = tag("connection", named + relation, **{"class": "federated"})
        body += tag("aliases", enabled="yes")
        body += "".join(self.column(n) for n in [*self.columns, *self.calculations])
        body += "".join(self.instance(field) for field in self.palettes)
        encodings = ""
        for field, colors in self.palettes.items():
            maps = "".join(tag("map", tag("bucket", escape(f'"{value}"')), to=shade)
                           for value, shade in colors.items())
            encodings += tag("encoding", maps, attr="color", field=self.pill(field), type="palette")
        if encodings:
            body += tag("style", tag("style-rule", encodings, element="mark"))
        return tag("datasource", body, caption=self.caption, inline="true", name=self.name,
                   version="18.1")


class Workbook:
    def __init__(self, theme, name):
        self.theme, self.name = theme, name
        self.sources, self.sheets, self.dashboards = [], {}, []
        self.parameters, self.clicks = {}, []
        self.renamed = {}  # calculation -> the parameter that decides what it shows

    def add_source(self, table, caption, columns, calculations=None, formats=None):
        source = Source(table, caption, columns, calculations or {}, formats or {})
        self.sources.append(source)
        return source

    def add_parameter(self, name, values, default):
        self.parameters[name] = Parameter(name, values, default)

    def add_sheet(self, name, source, title="", rows=(), cols=(), mark="Bar", color=None, detail=(),
                  label=None, sort_by=None, descending=True, top=None, keep=None, only=(),
                  number=False, colors=None, key=None, tooltip=(), axis_range=None, hide_axis=False,
                  axis_titles=False, change=None, label_size=None):
        """One chart.

        number: a big number instead of a chart, with change (a field) in small print below it

        only: true/false fields that must be true, applied before top
        top: (field to limit, count, expression to rank by, 'top' or 'bottom')
        colors: {value: shade} for a text field, or (lowest, highest, shades) for a number
        key: {words: shade}, the color key written under the title
        tooltip: extra fields for the text shown on hover
        label_size: draws the label in the color of its mark, at this size
        axis_range: ([fields], lowest, highest), to start above zero or give several axes one scale
        In a title, <Name> shows the current value of the parameter called Name, and words in
        brackets at the end become a small gray hint.
        """
        only = [f"none:{field}" for field in only]
        shown = [*rows, *cols, *detail, *(f for f in (label, color) if f), *tooltip]
        if isinstance(colors, dict):
            source.palettes[color] = colors
        shown += [change] if change else []
        fields = shown + only + [f for f in (sort_by, keep and keep[0], top and top[0]) if f]
        chosen = source.parameters_used(fields) | set(re.findall(r"<([^>]+)>", title))

        known = tag("datasource", caption=source.caption, name=source.name)
        used = source.dependencies(fields)
        if chosen:
            known += tag("datasource", caption="Parameters", name="Parameters")
            used = tag("datasource-dependencies", "".join(self.parameters[p].xml() for p in sorted(chosen)),
                       datasource="Parameters") + used
        view = tag("datasources", known) + used
        filtered = []
        for field in only:
            view += tag("filter", tag("groupfilter", function="member", level=source.pill(field), member="true"),
                        column=source.full(field), context="true", **{"class": "categorical"})
            filtered.append(field)
        if keep:  # (field, smallest, largest)
            view += tag("filter", tag("min", str(keep[1])) + tag("max", str(keep[2])),
                        column=source.full(keep[0]), **{"class": "quantitative",
                                                        "included-values": "in-range"})
            filtered.append(keep[0])
        if top:
            field, count, expression, end = top
            ordered = tag("groupfilter", tag("groupfilter", function="level-members", level=source.pill(field)),
                          direction="DESC" if end == "top" else "ASC", expression=expression, function="order")
            view += tag("filter", tag("groupfilter", ordered, count=count, end="top", function="end",
                                      units="records"),
                        column=source.full(field), **{"class": "categorical"})
            filtered.append(field)
        if sort_by:
            view += tag("computed-sort", column=source.full(rows[0]), using=source.full(sort_by),
                        direction="DESC" if descending else "ASC")
        if filtered:
            view += tag("slices", "".join(tag("column", source.full(f)) for f in filtered))
        view += tag("aggregation", value="true")

        encodings = tag("color", column=source.full(color)) if color else ""
        encodings += "".join(tag("lod", column=source.full(f)) for f in detail)
        encodings += tag("text", column=source.full(label)) if label else ""
        encodings += tag("text", column=source.full(change)) if change else ""
        encodings += "".join(tag("tooltip", column=source.full(f)) for f in tooltip)
        pane = tag("view", tag("breakdown", value="auto")) + tag("mark", **{"class": mark})
        pane += tag("encodings", encodings) if encodings else ""
        if not number:
            pane += tag("customized-tooltip", tag("formatted-text", self._tooltip(source, shown, self.renamed)))
        if number:
            pane += tag("customized-label", tag("formatted-text", text_run(
                f"<{source.full(label)}>", 18, self.theme.ink, STRONG) + (text_run(
                    f"\n<{source.full(change)}> (last 30 days vs prior 30)", 9, self.theme.muted) if change else "")))
        if label_size:  # no color given, so the words take the color of their mark
            pane += tag("customized-label", tag("formatted-text", tag(
                "run", escape(f"<{source.full(label)}>"), fontname=STRONG, fontsize=label_size)))
        looks = [("mark-labels-show", "true" if label else "false"), ("mark-labels-cull", "true")]
        if not color:
            looks.append(("mark-color", self.theme.accent))
        if mark == "Area":
            looks.append(("mark-transparency", 220 if color else 150))
        pane += tag("style", rule("mark", *looks))

        table = tag("view", view)
        table += tag("style", self._style(source, rows, cols, color, colors, axis_range, hide_axis,
                                          axis_titles, number))
        table += tag("panes", tag("pane", pane, **{"selection-relaxation-option": "selection-relaxation-allow"}))
        table += tag("rows", self._shelf(source, rows)) + tag("cols", self._shelf(source, cols))
        heading = tag("layout-options", tag("title", tag("formatted-text", self._title(
            title or name, key, number))))
        self.sheets[name] = tag("worksheet", heading + tag("table", table) + simple_id(name), name=name)
        return name

    def _title(self, title, key, number):
        title = re.sub(r"<([^>]+)>", r"<[Parameters].[\1]>", title)
        if number:
            return text_run(title, 9, self.theme.muted)
        title, hint = re.fullmatch(r"(.*?)( \([^()]+\))?", title).groups()
        # Tableau drops a run that holds only a line break, so it ends the run before the key.
        end = "\n" if key else ""
        runs = text_run(title + ("" if hint else end), 11, self.theme.ink, STRONG)
        if hint:
            runs += text_run(f"  {hint.strip(' ()')}{end}", 9, self.theme.muted)
        for words, shade in (key or {}).items():
            runs += text_run("\u25a0 ", 10, shade) + text_run(words + "    ", 9, self.theme.muted)
        return runs

    @staticmethod
    def _tooltip(source, fields, names):
        """Text on hover: what the mark is in bold, then a line for each number."""
        # Fields made only to color a chart have names that end in "color".
        fields = [f for f in dict.fromkeys(fields) if not f.endswith("color")]
        what = [f for f in fields if f.startswith(("none:", "date:", "month:"))]
        runs = text_run(", ".join(f"<{source.full(f)}>" for f in what), 11, "#1f2933", STRONG)
        for field in fields:
            if field not in what:
                name = source.words(field.split(":", 1)[1])
                name = f"<[Parameters].[{names[name]}]>" if name in names else name
                runs += text_run(f"\n{name}:  ", 9, "#616e7c")
                runs += text_run(f"<{source.full(field)}>", 9, "#1f2933", STRONG)
        return runs

    @staticmethod
    def _shelf(source, fields):
        if not fields:
            return ""
        joined = [source.full(f) for f in fields]
        if len(joined) == 1:
            return joined[0]
        measures = all(HOW[f.split(":")[0]][2] == "qk" for f in fields)
        return "(" + (" + " if measures else " / ").join(joined) + ")"

    def _style(self, source, rows, cols, color, colors, axis_range, hide_axis, axis_titles, number):
        theme = self.theme
        axis = ""
        for scope, fields in (("rows", rows), ("cols", cols)):
            for field in fields:
                if HOW[field.split(":")[0]][2] != "qk":
                    continue
                here = {"class": "0", "field": source.full(field), "scope": scope}
                if axis_range and field in axis_range[0]:
                    axis += tag("encoding", attr="space", type="space", min=axis_range[1], max=axis_range[2],
                                **here, **{"field-type": "quantitative", "range-type": "fixed"})
                if hide_axis:
                    axis += tag("format", attr="display", value="false", **here)
                elif not axis_titles:
                    axis += tag("format", attr="title", value="", **here)
        axis += tag("format", attr="stroke-color", value=theme.grid)
        axis += tag("format", attr="tick-color", value=theme.grid) + tag("format", attr="color", value=theme.muted)
        style = tag("style-rule", axis, element="axis")
        for element, shade in (("worksheet", theme.muted), ("label", theme.muted), ("cell", theme.ink),
                               ("datalabel", theme.ink), ("axis-title", theme.muted)):
            style += rule(element, ("color", shade))
        if number:
            style += rule("cell", ("text-align", "left"))
        style += rule("table", ("background-color", theme.card), ("show-null-value-warning", "false"))
        style += rule("gridline", ("stroke-color", theme.grid, {"scope": "rows"}),
                      ("line-visibility", "off" if hide_axis else "on", {"scope": "rows"}),
                      ("line-visibility", "off", {"scope": "cols"}))
        style += rule("zeroline", ("line-visibility", "off"))
        for element in ("table-div", "header-div"):
            style += rule(element, *[("line-visibility", "off", {"scope": s}) for s in ("rows", "cols")])
        style += tag("style-rule", tag("format", attr="display-field-labels", scope="rows", value="false")
                     + tag("format", attr="display-field-labels", scope="cols", value="false"),
                     element="worksheet")
        if color and not isinstance(colors, dict):
            low, high, shades = colors
            kind = "ordered-diverging" if low < 0 < high else "ordered-sequential"
            palette = tag("color-palette", "".join(tag("color", s) for s in shades), custom="true", name="",
                          type=kind)
            style += tag("style-rule", tag("encoding", palette, attr="color", field=source.full(color), min=low,
                                           max=high, type="custom-interpolated"), element="mark")
        return style

    def on_click(self, dashboard, sheet, source, field, parameter):
        """Clicking a mark sets a parameter to the mark's value; clicking away sets it back."""
        self.clicks.append((dashboard, sheet, source, field, self.parameters[parameter]))

    def _actions(self):
        actions = ""
        for number, (dashboard, sheet, source, field, parameter) in enumerate(self.clicks, 1):
            body = tag("activation", type="on-select", **{"auto-clear": "true"})
            body += tag("source", dashboard=dashboard, type="sheet", worksheet=sheet)
            body += tag("agg-type", type="attr")
            body += tag("clear-option", type="assign-fixed-value", value=f"s:LROOT:{parameter.default}")
            body += tag("params", tag("param", name="source-field", value=source.full(field))
                        + tag("param", name="target-parameter", value=f"[Parameters].[{parameter.name}]"))
            actions += tag("edit-parameter-action", body, caption=f"{sheet} sets {parameter.name}",
                           name=f"[Action{number}_{uuid.uuid5(uuid.NAMESPACE_DNS, dashboard + sheet).hex.upper()}]")
        return tag("actions", actions) if actions else ""

    def add_dashboard(self, name, short_name, subtitle, zones, controls=(), width=1200, height=800):
        """Zones are (sheet or Note, x, y, width, height) on a 1200 by 800 page, below the two top rows.

        The page stretches to fill the window it is shown in.
        """
        self.dashboards.append((name, short_name, subtitle, zones, controls, width, height))

    def _dashboard(self, name, subtitle, zones, controls, width, height):
        theme = self.theme
        numbers = iter(range(3, 1000))

        def place(x, y, w, h):
            return dict(id=next(numbers), x=round(x * 100000 / width), y=round(y * 100000 / height),
                        w=round(w * 100000 / width), h=round(h * 100000 / height))

        # Top row: the title, then a drop-down for each parameter on a light box.
        left = width - 190 * len(controls)
        words = text_run(name + "\n", 15, theme.header_text, STRONG) + text_run(subtitle, 9, theme.header_muted)
        body = tag("zone", tag("formatted-text", words)
                   + zone_style(background_color=theme.header, padding=5),
                   **place(0, 0, left, HEADER), **{"type-v2": "text"})
        for i, control in enumerate(controls):
            box = zone_style(background_color="#ffffff", border_color=theme.header, border_style="solid",
                             border_width=6, padding=3)
            body += tag("zone", box, mode="compact", param=f"[Parameters].[{control}]",
                        **place(left + 190 * i, 0, 190, HEADER), **{"type-v2": "paramctrl"})

        # Second row: a button for each dashboard.
        each = width / len(self.dashboards)
        for i, (other, short_name, *_) in enumerate(self.dashboards):
            here = place(i * each, HEADER, each, BUTTONS)
            if other == name:
                words = tag("run", escape(short_name), fontalignment=1, fontcolor="#ffffff", fontname=STRONG,
                            fontsize=10)
                body += tag("zone", tag("formatted-text", words)
                            + zone_style(background_color=theme.accent, padding=4), **here,
                            **{"type-v2": "text"})
                continue
            state = tag("caption", escape(short_name))
            state += tag("button-caption-font-style", fontcolor=theme.header_text, fontname=PLAIN, fontsize=10)
            state += tag("format", attr="background-color", value=theme.header)
            goto = f'tabdoc:goto-sheet window-id="{unique_id("window " + other)}"'
            body += tag("zone", tag("button", tag("button-visual-state", state), action=goto,
                                    **{"button-type": "text"}) + zone_style(), **here,
                        **{"type-v2": "dashboard-object"})

        top = HEADER + BUTTONS + GAP
        for sheet, x, y, w, h in zones:
            if isinstance(sheet, Note):
                words = text_run(sheet.title + "\n", 11, theme.ink, STRONG) + text_run(sheet.words, 10, theme.muted)
                body += tag("zone", tag("formatted-text", words)
                            + zone_style(background_color=theme.card, padding=8),
                            **place(x + GAP, top + y + GAP, w - 2 * GAP, h - 2 * GAP), **{"type-v2": "text"})
                continue
            body += tag("zone", zone_style(background_color=theme.card, padding=6), name=sheet,
                        **place(x + GAP, top + y + GAP, w - 2 * GAP, h - 2 * GAP))
        page = tag("zone", body + zone_style(background_color=theme.page), h=100000, w=100000, x=0, y=0, id=2,
                   **{"type-v2": "layout-basic"})
        extra = ""
        if controls:
            extra = tag("datasources", tag("datasource", caption="Parameters", name="Parameters"))
            extra += tag("datasource-dependencies", "".join(self.parameters[c].xml() for c in sorted(controls)),
                         datasource="Parameters")
        size = tag("size", minheight=800, minwidth=1100)
        return tag("dashboard", "<style />" + size + extra + tag("zones", page) + simple_id("dashboard " + name),
                   name=name)

    def save(self, path, hyper_file):
        inside = f"Data/{Path(hyper_file).name}"
        windows, pages = "", ""
        for number, (name, _, subtitle, zones, controls, width, height) in enumerate(self.dashboards):
            pages += self._dashboard(name, subtitle, zones, controls, width, height)
            views = "".join(tag("viewpoint", tag("zoom", type="entire-view"), name=zone[0])
                            for zone in zones if not isinstance(zone[0], Note))
            first = {"maximized": "true"} if number == 0 else {}
            windows += tag("window", tag("viewpoints", views) + tag("active", id="-1") + simple_id("window " + name),
                           name=name, **{"class": "dashboard"}, **first)
        for name in self.sheets:
            windows += tag("window", EDITOR_PANELS + simple_id("window sheet " + name), name=name, hidden="true",
                           **{"class": "worksheet"})
        parameters = tag("aliases", enabled="yes") + "".join(p.xml() for p in self.parameters.values())
        body = tag("document-format-change-manifest", "".join(tag(name) for name in FORMAT_FEATURES))
        body += tag("preferences") + tag(
            "datasources", tag("datasource", parameters, hasconnection="false", inline="true", name="Parameters",
                               version="18.1") + "".join(s.xml(inside) for s in self.sources))
        body += self._actions() + tag("worksheets", "".join(self.sheets.values()))
        body += tag("dashboards", pages) + tag("windows", windows)
        document = "<?xml version='1.0' encoding='utf-8' ?>\n" + tag(
            "workbook", body, version="18.1", **{"source-build": "2026.3.0", "source-platform": "mac",
                                               "xmlns:user": "http://www.tableausoftware.com/xml/user"})
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as package:
            package.writestr(Path(path).with_suffix(".twb").name, document)
            package.write(hyper_file, inside)
