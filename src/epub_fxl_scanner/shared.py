import ast
import operator
from pathlib import Path
import runpy
import tomllib
import re
from typing import Iterable
from collections import defaultdict
from types import SimpleNamespace
from types import ModuleType

config_path = Path("config.toml")

# old config paths
old_config_path_030_txt = Path("030-measure-page-size.txt")
old_config_path_050_py = Path("050-measure-crop-size.py")
old_config_path_050_txt = Path("050-measure-crop-size.txt")

debug_load_config = False


book_metadata_attributes = (
    "title",
    "subject",
    "subtitle",
    "editor",
    "compiler",
    "author",
    "introducer",
    "translator",
    "contributor",
    "publisher",
    "publisher_url",
    "date",
    "edition",
    "language",
    "extent",
    "isbn",
    "isbn_pages",
    "goodreads",
    "original",
    "description",
    "store_url",
    "cover_image",
    "front_cover_page",
    "git_repo_mirror_urls",
)


def _set_book_metadata_defaults(config):
    r'''
    original = getattr(config, "original", None) or {}
    for field in ("language", "title", "subtitle", "date", "isbn", "goodreads", "store_url"):
        attr = f"original_{field}"
        if not hasattr(config, attr):
            setattr(config, attr, original.get(field))
    '''

    for attr in book_metadata_attributes:
        if not hasattr(config, attr):
            setattr(config, attr, None)


_CONFIG_REFERENCE = re.compile(r"\{\{([A-Za-z_][A-Za-z0-9_]*)\}\}|\{([A-Za-z_][A-Za-z0-9_]*)\}")


_ARITHMETIC_OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
}


def evaluate_config_expression(expression, resolve):
    """Evaluate numeric arithmetic with braced config references."""
    def evaluate(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            return node.value
        if isinstance(node, ast.Set) and len(node.elts) == 1 and isinstance(node.elts[0], ast.Name):
            name = node.elts[0].id
            value = resolve(name)
            if type(value) not in (int, float):
                raise ValueError(f"{{{name}}} must refer to a number")
            return value
        if isinstance(node, ast.BinOp) and type(node.op) in _ARITHMETIC_OPERATORS:
            return _ARITHMETIC_OPERATORS[type(node.op)](evaluate(node.left), evaluate(node.right))
        if isinstance(node, ast.UnaryOp):
            if isinstance(node.op, ast.UAdd):
                return +evaluate(node.operand)
            if isinstance(node.op, ast.USub):
                return -evaluate(node.operand)
        raise ValueError(f"Unsupported arithmetic syntax: {ast.unparse(node)}")

    try:
        return evaluate(ast.parse(expression.strip(), mode="eval").body)
    except KeyError as exc:
        raise ValueError(f"Unknown config reference {{{exc.args[0]}}}") from exc
    except (SyntaxError, ArithmeticError) as exc:
        raise ValueError(f"Invalid arithmetic expression {expression!r}: {exc}") from exc


def _printed_number(label):
    if label.isdecimal():
        return int(label)
    if not re.fullmatch(r"M{0,3}(CM|CD|D?C{0,3})(XC|XL|L?X{0,3})(IX|IV|V?I{0,3})", label):
        raise ValueError(f"invalid Roman numeral {label!r}")
    digits = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)
    total = previous = 0
    for letter in reversed(label):
        value = digits[letter]
        total += -value if value < previous else value
        previous = value
    return total


def _printed_range(spec):
    match = re.fullmatch(r"([IVXLCDM]+|[0-9]+)\s*([-+])\s*([IVXLCDM]+|[0-9]+)", spec.strip().upper())
    if not match:
        raise ValueError(f"invalid printed page range {spec!r}")
    start, operator, end = match.groups()
    roman = start.isalpha()
    if end.isalpha() and (not roman or operator == "+"):
        raise ValueError(f"expected a decimal endpoint or offset in {spec!r}")
    first = _printed_number(start)
    last = _printed_number(end)
    if operator == "+":
        last += first
    if first < 1 or last < first:
        raise ValueError(f"invalid printed page range {spec!r}")
    return roman, first, last - first + 1


def _set_book_part_defaults(parts):
    """Resolve physical and printed ranges and return the total physical length."""
    physical = arabic = roman = 1
    extras = set()
    for index, part in enumerate(parts):
        key = f"physical_book_parts[{index}]"
        if not isinstance(part, dict):
            raise ValueError(f"{key} must be a table")
        numbered = part.setdefault("numbered", True)
        size = part.get("num_pages")
        if size is not None and (type(size) is not int or size <= 0):
            raise ValueError(f"{key}.num_pages must be a positive integer")
        if isinstance(numbered, str) and numbered != "roman":
            try:
                is_roman, first, length = _printed_range(numbered)
            except ValueError as exc:
                raise ValueError(f"{key}.numbered: {exc}") from exc
            if size is not None and size != length:
                raise ValueError(f"{key}.num_pages disagrees with {numbered!r}")
            part["num_pages"] = size = length
        else:
            if type(numbered) is not bool and numbered != "roman":
                raise ValueError(f"{key}.numbered must be a page range, boolean or 'roman'")
            if size is None:
                raise ValueError(f"{key} requires num_pages or a printed page range")
            is_roman = numbered == "roman"
            first = roman if is_roman else arabic if numbered else None

        part.setdefault("color_pages", False)
        part["first_physical_page"] = physical
        part["first_printed_page"] = first
        physical += size
        if is_roman or numbered is False:
            extras.add(index)
            if is_roman:
                roman = first + size
        else:
            if first != arabic:
                raise ValueError(f"{key}.numbered must start at Arabic page {arabic}")
            arabic += size

    _assign_output_pages(parts, extras)
    return physical - 1


def _assign_output_pages(parts, extras):
    # Attach each move to the last physical occurrence of its target.
    # Traversing these groups also handles moves whose targets move themselves.
    targets = {}
    for index, part in enumerate(parts):
        if "name" in part:
            if not isinstance(part["name"], str) or not part["name"].strip():
                raise ValueError(f"physical_book_parts[{index}].name must be a nonempty string")
            targets[part["name"]] = index

    after = defaultdict(list)
    main, automatic, end = [], [], []
    for index, part in enumerate(parts):
        target = part.get("moved_after")
        if target is None:
            (automatic if index in extras else main).append(index)
        elif target == "end":
            end.append(index)
        elif isinstance(target, str) and target in targets:
            after[targets[target]].append(index)
        else:
            raise ValueError(f"physical_book_parts[{index}].moved_after has unknown target {target!r}")

    pending = list(reversed(main + automatic + end))
    output = 1
    visited = 0
    while pending:
        index = pending.pop()
        part = parts[index]
        if index not in extras and output != part["first_printed_page"]:
            raise ValueError(f"moved_after would shift Arabic page {part['first_printed_page']} to {output}")
        part["first_output_page"] = output
        output += part["num_pages"]
        visited += 1
        pending.extend(reversed(after[index]))
    if visited != len(parts):
        raise ValueError("Cycle in physical_book_parts moved_after targets")


# Resolve page defaults through the same dependency chain as explicit expressions.
_PAGE_DEFAULTS = {
    "cover_inside_back_page": ("num_pages", 1),
    "cover_outside_backspine_page": ("cover_inside_back_page", 1),
    "cover_outside_front_page": ("cover_inside_back_page", 2),
    "cover_inside_front_page": ("cover_inside_back_page", 3),
    "jacket_inside_back_page": ("num_pages", 5),
    "jacket_outside_backspine_page": ("jacket_inside_back_page", 1),
    "jacket_outside_front_page": ("jacket_inside_back_page", 2),
    "jacket_inside_front_page": ("jacket_inside_back_page", 3),
}


def _expand_config_references(values, *, strict=True):
    resolved = {}
    pending = []

    def resolve(name):
        if name in resolved:
            return resolved[name]
        if name in pending:
            chain = " -> ".join([*pending, name])
            raise ValueError(f"Circular config reference: {chain}")
        pending.append(name)
        try:
            if strict and name == "num_pages" and values.get("physical_book_parts"):
                resolved[name] = _set_book_part_defaults(resolve("physical_book_parts"))
            else:
                resolved[name] = expand(values[name])
            return resolved[name]
        finally:
            pending.pop()

    def substitute(match):
        escaped, name = match.groups()
        if escaped:
            return "{" + escaped + "}"
        if name not in values:
            return match.group()
        value = resolve(name)
        if isinstance(value, (list, dict)):
            raise ValueError(f"Config reference {{{name}}} must refer to a scalar value")
        return str(value)

    def expand(value):
        try:
            return expand_value(value)
        except ValueError:
            if strict:
                raise
            return value

    def expand_value(value):
        if isinstance(value, str):
            return _CONFIG_REFERENCE.sub(substitute, value)
        if isinstance(value, list):
            return [expand(item) for item in value]
        if isinstance(value, dict):
            if value.keys() == {"expr"}:
                expression = value["expr"]
                if not isinstance(expression, str):
                    raise ValueError(f"Config expression in {pending[-1]} must be a string")
                try:
                    return evaluate_config_expression(expression, resolve)
                except ValueError as exc:
                    raise ValueError(f"Config expression in {pending[-1]}: {exc}") from exc
            return {key: expand(item) for key, item in value.items()}
        return value

    return {name: resolve(name) for name in values}


# Clockwise degrees for odd and even pages, respectively.
SCAN_ROTATIONS = {
    "inside": (270, 90),
    "outside": (90, 270),
    "top": (0, 0),
    "bottom": (180, 180),
}


def load_config(config_path=config_path, base_config=None, *, strict=True, **kwargs):
    """With strict=False, keep unresolved values and skip scanner defaults and validation."""

    def apply_overrides(values):
        """
        Override top-level scalar settings before computing scanner settings.

        None leaves the configured value unchanged.
        """
        for key, value in kwargs.items():
            if value is None:
                continue
            current = values.get(key)
            if isinstance(current, dict) and current.keys() == {"expr"}:
                current = None
            if isinstance(current, (list, dict)) or not isinstance(value, (str, int, float)):
                raise TypeError(f"Only scalar config settings can be overridden: {key}")
            values[key] = value

    config_path = Path(config_path)
    if debug_load_config:
        print(f"loading config: {config_path}")

    if config_path == Path("config.toml") and not config_path.exists():
        if Path("config.py").exists() or Path("000-config.py").exists():
            raise FileNotFoundError("Run scripts/import-config.py to create config.toml.")
        # Retain support for the original measurement files.
        config = None
        if old_config_path_030_txt.exists():
            config = load_bash_config(old_config_path_030_txt)
        if old_config_path_050_py.exists():
            base_config = config
            values = {
                name: value
                for name, value in runpy.run_path(str(old_config_path_050_py)).items()
                if not name.startswith("_") and not isinstance(value, ModuleType)
            }
            apply_overrides(values)
        elif old_config_path_050_txt.exists() or config is not None:
            if old_config_path_050_txt.exists():
                config = load_bash_config(old_config_path_050_txt, base_config=config)
            apply_overrides(vars(config))
            _set_book_metadata_defaults(config)
            return config
        else:
            raise FileNotFoundError(config_path)
    else:
        with config_path.open("rb") as file:
            values = tomllib.load(file)
        if base_config is not None:
            values = vars(base_config) | values
        apply_overrides(values)
        if not strict:
            return SimpleNamespace(**_expand_config_references(values, strict=False))
        parts = values.setdefault("physical_book_parts", [])
        if not isinstance(parts, list):
            raise ValueError("physical_book_parts must be a list")
        if parts:
            # Include num_pages in the keys resolved during reference expansion.
            values.setdefault("num_pages", 0)
        for name, (source, offset) in _PAGE_DEFAULTS.items():
            values.setdefault(name, {"expr": f"{{{source}}} + {offset}"})
        values = _expand_config_references(values)

    config = base_config if base_config is not None else SimpleNamespace()
    for key, value in values.items():
        if debug_load_config:
            print(f"setting config: {key}={value!r}")
        setattr(config, key, value)

    if not hasattr(config, "physical_book_parts"):
        config.physical_book_parts = []

    if not hasattr(config, "missing_pages"):
        config.missing_pages = []

    # Select these ebook pages in order to recover the physical book.
    if config.physical_book_parts:
        config.physical_page_sequence = ",".join(
            f"{part['first_output_page']}-{part['first_output_page'] + part['num_pages'] - 1}"
            for part in config.physical_book_parts
        )
    else:
        config.physical_page_sequence = f"1-{config.num_pages}" if config.num_pages else ""

    # allow appending some pages
    # without having to rename all files
    config.max_num_pages = int(max(
        config.num_pages + 100,
        config.num_pages * 1.2,
    ))

    config.page_num_width = len(str(config.max_num_pages))

    def hasattrs(obj, attrs):
        "does the object have all attributes?"
        for attr in attrs:
            if not hasattr(obj, attr):
                return False
        return True

    if not hasattr(config, "scan_top_edge"):
        if hasattrs(config, ("do_rotate", "rotate_odd", "rotate_even")):
            # infer scan_top_edge for backward-compatibility with old configs
            if config.do_rotate == True:
                if (config.rotate_odd, config.rotate_even) == (270, 90):
                    config.scan_top_edge = "inside"
                elif (config.rotate_odd, config.rotate_even) == (180, 180):
                    config.scan_top_edge = "bottom"
            elif config.do_rotate == False:
                config.scan_top_edge = "top"

    assert config.scan_top_edge in SCAN_ROTATIONS, f"config.scan_top_edge={config.scan_top_edge!r}"

    if not hasattrs(config, ("page_width_mm", "page_height_mm")):
        if hasattrs(config, ("scan_x", "scan_y")):
            # infer (page_width_mm, page_height_mm) for backward-compatibility with old configs
            if config.scan_top_edge == "inside":
                # rotate by 90 degrees
                config.page_width_mm = config.scan_y
                config.page_height_mm = config.scan_x
            elif config.scan_top_edge == "outside":
                # rotate by 90 degrees
                config.page_width_mm = config.scan_y
                config.page_height_mm = config.scan_x
            else:
                # rotate by 0 or 180 degrees
                config.page_width_mm = config.scan_x
                config.page_height_mm = config.scan_y

    if not hasattr(config, "unbinded_page_width_mm"):
        # assume that a width of 5 mm was removed by unbinding the book
        config.unbinded_page_width_mm = config.page_width_mm - 5

    if not hasattr(config, "borderless_print"):
        if config.unbinded_page_width_mm == config.page_width_mm:
            config.borderless_print = True
        else:
            config.borderless_print = False

    # NOTE this creates a two-way-binding between settings and config
    settings = vars(config)

    settings.setdefault("book_width_mm", config.page_width_mm + 0.5)
    if config.page_width_mm == 0 and config.book_width_mm == 0.5:
        # fix the broken default value
        # book_width_mm = { expr = "{page_width_mm} + 0.5" }
        config.book_width_mm = 0

    settings.setdefault("book_height_mm", config.page_height_mm)

    if "pages_block_depth_mm" in settings:
        settings.setdefault("book_depth_mm", config.pages_block_depth_mm + 0.6)
    else:
        config.pages_block_depth_mm = 0
        settings.setdefault("book_depth_mm", 0)
    if config.pages_block_depth_mm == 0 and config.book_depth_mm == 0.6:
        # fix the broken default value
        # book_depth_mm = { expr = "{pages_block_depth_mm} + 0.6" }
        config.book_depth_mm = 0

    for position in ("front_top", "front_bottom", "back_top", "back_bottom"):
        settings.setdefault(f"unbinded_page_width_{position}_mm", config.unbinded_page_width_mm)

    settings.setdefault("book_weight_gram", 0)

    if "crop_size" in settings:
        width, height = config.crop_size
        settings.setdefault("crop_even_box", (0, 0, width, height))
        if "crop_x" in settings:
            settings.setdefault("crop_odd_box", (config.crop_x, 0, config.crop_x + width, height))

    # Scanner geometry:
    # X is parallel to the scan top edge.
    # Y is the feed direction.
    # Keep these derived values separate from physical page size.
    config.rotate_odd, config.rotate_even = SCAN_ROTATIONS[config.scan_top_edge]
    config.do_rotate = config.scan_top_edge != "top"
    if config.scan_top_edge in ("inside", "outside"):
        config.scan_width_mm = config.page_height_mm
        config.scan_height_mm = config.unbinded_page_width_mm
    else:
        config.scan_width_mm = config.unbinded_page_width_mm
        config.scan_height_mm = config.page_height_mm

    # TODO verify: 040-scan-pages.py should try to add scan_margin
    # to the scan left + right + bottom edges
    # as permitted by config.max_scan_width_mm and config.max_scan_height_mm
    # yes?
    # config.margined_scan_width_mm
    # config.margined_scan_height_mm

    if not hasattrs(config, ("max_scan_width_mm", "max_scan_height_mm")):
        # infer scanner limits from my DIN A4 document scanner: Brother ADS-2400N
        config.max_scan_width_mm = 215.88
        config.max_scan_height_mm = 355.567

    if config.scan_width_mm > config.max_scan_width_mm:
        raise ValueError(
            f"scan_top_edge requires a scan width of {config.scan_width_mm} mm,"
            f" but the scanner supports only {config.max_scan_width_mm} mm"
        )
    if config.scan_height_mm > config.max_scan_height_mm:
        raise ValueError(
            f"scan_top_edge requires a scan height of {config.scan_height_mm} mm,"
            f" but the scanner supports only {config.max_scan_height_mm} mm"
        )

    if not hasattr(config, "outside_edge_detection_min_margin_mm"):
        config.outside_edge_detection_min_margin_mm = 2.0

    # TODO? remove in favor of config.edge_deskew_mode
    config.use_three_edge_deskew = config.scan_top_edge == "inside"
    # "outside edge is reliable" means:
    # the physical outside edge can be detected reliably
    # because the scanned image contains enough of the gray scanner background
    # so there is enough visible contrast between the physical outside edge and the scanner background
    config.outside_edge_is_reliable = (
        # TODO verify:
        # does "config.use_three_edge_deskew == True" always mean
        # that we can reliably detect the physical outside edge?
        config.use_three_edge_deskew
        or (
            config.max_scan_width_mm - config.unbinded_page_width_mm
            >= config.outside_edge_detection_min_margin_mm
        )
    )
    # config for 065-remove-page-borders.py
    # NOTE this "edge deskew" is different from the "content deskew" in 070-deskew.py
    if config.use_three_edge_deskew:
        config.edge_deskew_mode = "three_edges"
    elif config.outside_edge_is_reliable:
        config.edge_deskew_mode = "two_edges"
    elif config.scan_top_edge == "top":
        config.edge_deskew_mode = "bottom_only"
    else:
        config.edge_deskew_mode = "top_only"

    # FIXME
    # scanimage: rounded value of br-x from 216 to 215.88
    # scanimage: rounded value of br-y from 166 to 165.985
    # no, this depends on the scanner model = sane backend
    r'''
    def snap_mm(name, mm, max_mm, dpi):
        mm_bak = mm
        if max_mm:
            mm = min(mm, max_mm)
        mm_per_inch = 25.4
        px = mm * dpi / mm_per_inch
        # px = int(px) # wrong
        px = round(px) # wrong?
        mm = px * mm_per_inch / dpi
        if mm != mm_bak:
            print(f"snap_mm {name}: {mm_bak} -> {mm}")
        return mm
    config.scan_x = snap_mm("scan_x", config.scan_x, config.max_scan_x, config.scan_resolution)
    config.scan_y = snap_mm("scan_y", config.scan_y, config.max_scan_y, config.scan_resolution)
    '''

    def get_rotated_x_y(config, x, y):
        if config.do_rotate and config.rotate_odd in (90, 270):
            # rotate by 90 or 270 degrees
            x, y = y, x
        return x, y

    # scanned image size after 060-rotate-crop.py
    # NOTE dont apply crop
    (
        config.rotated_scan_x,
        config.rotated_scan_y
    ) = get_rotated_x_y(config, config.scan_width_mm, config.scan_height_mm)

    def px_of_mm(mm, dpi):
        return mm * dpi / 25.4

    dpi = config.scan_resolution

    (
        config.page_width_px,
        config.page_height_px
    ) = (
        px_of_mm(config.page_width_mm, dpi),
        px_of_mm(config.page_height_mm, dpi)
    )

    if config.rotated_scan_y:
        config.rotated_scan_aspect = config.rotated_scan_x / config.rotated_scan_y
    else:
        # avoid ZeroDivisionError
        config.rotated_scan_aspect = None

    # NOTE config.scan_margin is deprecated in favor of config.scan_margin_mm
    if not hasattr(config, "scan_margin"):
        if not hasattr(config, "scan_margin_mm"):
            config.scan_margin_mm = 10
        config.scan_margin = config.scan_margin_mm
    elif not hasattr(config, "scan_margin_mm"):
        # hasattr(config, "scan_margin") == True
        config.scan_margin_mm = config.scan_margin

    assert config.scan_margin_mm == config.scan_margin

    config.margined_scan_width_mm = min(
        config.scan_width_mm + config.scan_margin,
        config.max_scan_width_mm
    )
    config.margined_scan_height_mm = min(
        config.scan_height_mm + config.scan_margin,
        config.max_scan_height_mm
    )

    # TODO remove?
    (
        config.rotated_margined_scan_x,
        config.rotated_margined_scan_y
    ) = get_rotated_x_y(
        config,
        config.margined_scan_width_mm,
        config.margined_scan_height_mm,
    )

    # thresholds for color leveling should be symmetrical:
    # lowthresh + highthresh == 1
    # so it is enough to specify only the low threshold
    if hasattr(config, "lowthresh") and not hasattr(config, "highthresh"):
        config.highthresh = 1 - config.lowthresh
    if not hasattr(config, "text_lowthresh"):
        config.text_lowthresh = config.lowthresh
    if hasattr(config, "text_lowthresh") and not hasattr(config, "text_highthresh"):
        config.text_highthresh = 1 - config.text_lowthresh
    if not hasattr(config, "images_lowthresh"):
        config.images_lowthresh = config.lowthresh
    if hasattr(config, "images_lowthresh") and not hasattr(config, "images_highthresh"):
        config.images_highthresh = 1 - config.images_lowthresh

    if not hasattr(config, "cover_lowthresh"):
        config.cover_lowthresh = 70 / 255 # 27.450 / 100
    if not hasattr(config, "cover_highthresh"):
        config.cover_highthresh = 230 / 255 # 90.196 / 100

    if not hasattr(config, "color_pages"):
        config.color_pages = []
    else:
        # hasattr(config, "color_pages") == True
        if config.color_pages == "all":
            # fix config.color_pages.append
            config.color_pages = list(range(1, config.num_pages + 1))

    for index, part in enumerate(config.physical_book_parts):
        spec = part["color_pages"]
        if spec is False:
            continue
        if spec is True:
            spec = "all"
        if not isinstance(spec, str):
            raise ValueError(f"physical_book_parts[{index}].color_pages must be a boolean or page spec")
        pages = parse_page_sequence(spec, part["num_pages"])
        if 0 in pages:
            raise ValueError(f"physical_book_parts[{index}].color_pages starts at page 1")
        config.color_pages.extend(part["first_output_page"] + page - 1 for page in pages)
    if config.physical_book_parts:
        config.color_pages = sorted(set(config.color_pages))

    if not hasattr(config, "grayscale_pages"):
        config.grayscale_pages = []

    if hasattr(config, "front_cover_page"):
        raise ValueError(f"FIXME migrate config to: cover_outside_front_page = {config.front_cover_page}")

    if hasattr(config, "back_cover_page"):
        raise ValueError(f"FIXME migrate config to: cover_outside_backspine_page = {config.back_cover_page}")

    if not hasattr(config, "cover_has_inside"):
        config.cover_has_inside = False

    if not hasattr(config, "cover_has_jacket"):
        config.cover_has_jacket = False

    # Legacy Python configs skip TOML reference expansion.
    for name, (source, offset) in _PAGE_DEFAULTS.items():
        if not hasattr(config, name):
            setattr(config, name, getattr(config, source) + offset)

    config.main_book_cover_page = config.cover_outside_front_page
    if config.cover_has_jacket:
        config.main_book_cover_page = config.jacket_outside_front_page

    if not hasattr(config, "cover_pages"):
        config.cover_pages = []
        if config.cover_has_inside:
            config.cover_pages.extend([
                config.cover_inside_back_page,
                config.cover_outside_backspine_page,
                config.cover_outside_front_page,
                config.cover_inside_front_page,
            ])
        else:
            config.cover_pages.extend([
                config.cover_outside_backspine_page,
                config.cover_outside_front_page,
            ])

        if config.cover_has_jacket:
            config.cover_pages.extend([
                config.jacket_inside_back_page,
                config.jacket_outside_backspine_page,
                config.jacket_outside_front_page,
                config.jacket_inside_front_page,
            ])

        if config.extra_cover_pages:
            config.cover_pages.extend(config.extra_cover_pages)

    # add config.cover_pages to config.color_pages by default
    # if cover pages are grayscale pages, then add them to config.grayscale_pages
    for page_num in config.cover_pages:
        if page_num in config.grayscale_pages: continue
        config.color_pages.append(page_num)

    if not hasattr(config, "image_pages"):
        # infer image_pages from color_pages
        config.image_pages = config.color_pages

    if not hasattr(config, "deskew_fix_page_size_keep_small_pages"):
        config.deskew_fix_page_size_keep_small_pages = False

    # TODO validate config
    # if orientation_is_portrait and (scan_x < scan_y) and do_rotate:

    if getattr(config, "deskew_white_lightness_threshold", None) != None:
        assert 0 <= config.deskew_white_lightness_threshold <= 1

    if getattr(config, "deskew_black_lightness_threshold", None) != None:
        assert 0 <= config.deskew_black_lightness_threshold <= 1

    if getattr(config, "deskew_dark_lightness_threshold", None) != None:
        assert 0 <= config.deskew_dark_lightness_threshold <= 1

    if not hasattr(config, "epub_image_format"):
        config.epub_image_format = "avif"

    if not hasattr(config, "epub_text_format"):
        config.epub_text_format = "html"

    if not hasattr(config, "epub_images_directory_path"):
        config.epub_images_directory_path = "OEBPS/images"

    _set_book_metadata_defaults(config)

    return config


def get_page_num(path):
    # parse page number: "001.jpg" -> 1
    if not isinstance(path, Path):
        path = Path(path)
    m = re.match(r"^(\d+)", path.name)
    # page_num = int(m.group(1)) if m else 0
    page_num = int(m.group(1)) # can throw
    return page_num


def compress_paths(paths: Iterable[str | Path]) -> str:
    """
    Compress a list of file paths into Bash brace expansion syntax.

    Example:
        >>> compress_paths([
        ...     "common-dir/001.tiff",
        ...     "common-dir/003.tiff",
        ...     "common-dir/005.tiff",
        ... ])
        'common-dir/{001,003,005}.tiff'

        >>> compress_paths([
        ...     Path("foo/a.txt"),
        ...     Path("foo/b.txt"),
        ... ])
        'foo/{a,b}.txt'
    """
    paths = [Path(p) for p in paths]

    if not paths:
        return ""

    groups = defaultdict(list)

    for path in paths:
        stem = path.stem
        suffix = "".join(path.suffixes)
        parent = path.parent

        groups[(parent, suffix)].append(stem)

    results = []

    for (parent, suffix), stems in groups.items():
        stems = sorted(stems)

        # Find longest common prefix/suffix of stems
        prefix = stems[0]
        for s in stems[1:]:
            i = 0
            while i < min(len(prefix), len(s)) and prefix[i] == s[i]:
                i += 1
            prefix = prefix[:i]

        suffix_part = stems[0]
        for s in stems[1:]:
            i = 0
            while (
                i < min(len(suffix_part), len(s))
                and suffix_part[-(i + 1)] == s[-(i + 1)]
            ):
                i += 1
            suffix_part = suffix_part[len(suffix_part) - i :] if i else ""

        middles = []
        valid = True
        for s in stems:
            if not (s.startswith(prefix) and s.endswith(suffix_part)):
                valid = False
                break
            middle = s[len(prefix) :]
            if suffix_part:
                middle = middle[: -len(suffix_part)]
            middles.append(middle)

        if valid and len(stems) > 1 and all(m for m in middles):
            filename = f"{prefix}{{{','.join(middles)}}}{suffix_part}{suffix}"
        elif len(stems) > 1:
            filename = f"{{{','.join(stems)}}}{suffix}"
        else:
            filename = stems[0] + suffix

        if parent == Path("."):
            results.append(filename)
        else:
            results.append(str(parent / filename))

    return " ".join(sorted(results))


def get_image_viewer_argstr(filenames, config):
    return f"{config.image_viewer} {compress_paths(filenames)}"


def latest_dst_exists(f_src, f_dst):
    """
    check if the latest version of dst exists
    """
    if not isinstance(f_src, Path): f_src = Path(f_src)
    if not isinstance(f_dst, Path): f_dst = Path(f_dst)
    if not f_dst.exists():
        # f_dst does not exist at all
        return False
    # f_dst exists
    if f_dst.stat().st_mtime < f_src.stat().st_mtime:
        # f_src was modified after f_dst
        # so f_dst is not the latest version
        return False
    # f_src was modified before f_dst
    # so f_dst is the latest version
    return True


def remove_done_files(files, dst, dst_suffix=None):
    """
    filter input files by existing output files

    if the corresponding output file
    exists and is not older than the input file
    then remove the input file

    if the corresponding output file
    does not exist or is older than the input file
    then keep the input file
    """
    if not isinstance(dst, Path): dst = Path(dst)
    files2 = []
    for f_src in files:
        if not isinstance(f_src, Path): f_src = Path(f_src)
        f_dst = dst / f_src.name
        if dst_suffix:
            f_dst = f_dst.with_suffix(dst_suffix)
        # if f_dst.exists():
        if latest_dst_exists(f_src, f_dst):
            continue
        files2.append(f_src)
    return files2


# ----------------------------------------------------------------------
# Page filter
# ----------------------------------------------------------------------

class PageFilter:
    # condition types
    LE = 0
    GE = 1
    RANGE = 2
    EQ = 3

    # modes
    MODE_CUSTOM = 0
    MODE_NONE = 1
    MODE_ALL = 2

    def __init__(self, spec: str):
        spec = spec.strip()

        self.mode = self.MODE_CUSTOM
        self.conditions = []

        if not spec or spec == "none":
            self.mode = self.MODE_NONE
            return

        if spec == "all":
            self.mode = self.MODE_ALL
            return

        for part in spec.split(","):
            part = part.strip()

            if not part:
                continue

            if "-" in part:

                if part.startswith("-") and part != "-":
                    end = int(part[1:])
                    self.conditions.append(
                        (self.LE, end)
                    )

                elif part.endswith("-"):
                    start = int(part[:-1])
                    self.conditions.append(
                        (self.GE, start)
                    )

                else:
                    start, end = part.split("-", 1)

                    start = int(start)
                    end = int(end)

                    if start > end:
                        raise ValueError(
                            f"Invalid range: {part}"
                        )

                    self.conditions.append(
                        (self.RANGE, start, end)
                    )

            else:
                value = int(part)

                self.conditions.append(
                    (self.EQ, value)
                )

    def __call__(self, page: int) -> bool:
        if self.mode == self.MODE_NONE:
            return False

        if self.mode == self.MODE_ALL:
            return True

        for cond in self.conditions:

            kind = cond[0]

            if kind == self.LE:

                if page <= cond[1]:
                    return True

            elif kind == self.GE:

                if page >= cond[1]:
                    return True

            elif kind == self.RANGE:

                if cond[1] <= page <= cond[2]:
                    return True

            else:  # self.EQ

                if page == cond[1]:
                    return True

        return False


def make_filter_page(spec: str):
    return PageFilter(spec)


def parse_page_sequence(
        spec,
        page_count,
    ):
    """
    Parse a logical page specification into an ordered sequence.

    Page zero is a special logical page and may occur multiple times.

    Examples:

        1-10
            -> [1, 2, ..., 10]

        0-10
            -> [0, 1, 2, ..., 10]

        0,1-5,0,15-20
            -> [0, 1, 2, 3, 4, 5, 0, 15, ..., 20]

        100-
            -> [100, 101, ..., page_count]

        -100
            -> [1, 2, ..., 100]

    Positive and negative page numbers refer to original PDF pages.
    Zero refers to the synthetic logical page zero.

    Returns:

        list[int]

    where:
        0     = logical zero page
        > 0   = one-based original PDF page number
    """

    spec = spec.strip()

    if not spec or spec == "none":
        return []

    if spec == "all":
        return list(
            range(
                1,
                page_count + 1,
            )
        )

    pages = []

    for part in spec.split(","):

        part = part.strip()

        if not part:
            continue

        # ----------------------------------------------------------
        # Single page
        # ----------------------------------------------------------

        if "-" not in part:

            page = int(part)

            if page == 0:
                pages.append(0)
                continue

            # Validate the original PDF page number.
            resolve_pdf_page_number(
                page,
                page_count,
            )

            # Convert negative page numbers to positive
            # one-based page numbers so the resulting sequence
            # is unambiguous.
            if page < 0:
                page = (
                    page_count
                    + page
                    + 1
                )

            pages.append(page)

            continue

        # ----------------------------------------------------------
        # Range
        # ----------------------------------------------------------

        if part == "-":
            raise ValueError(
                "invalid page range: '-'"
            )

        if part.startswith("-"):

            # Examples:
            #
            #   -10
            #
            # means pages 1-10.
            #
            # A negative range such as -10--1 is intentionally
            # not supported by the existing syntax.

            end = int(
                part[1:]
            )

            if end < 0:
                raise ValueError(
                    f"invalid page range: {part}"
                )

            if end == 0:
                pages.append(0)
                continue

            end = min(
                end,
                page_count,
            )

            pages.extend(
                range(
                    1,
                    end + 1,
                )
            )

            continue

        if part.endswith("-"):

            start = int(
                part[:-1]
            )

            if start < 0:
                raise ValueError(
                    f"invalid page range: {part}"
                )

            if start == 0:
                start = 0

            if start > page_count:
                raise ValueError(
                    f"page range {part} "
                    f"is outside the PDF page range"
                )

            pages.extend(
                range(
                    start,
                    page_count + 1,
                )
            )

            continue

        start, end = part.split(
            "-",
            1,
        )

        start = int(start)
        end = int(end)

        if start > end:
            raise ValueError(
                f"Invalid range: {part}"
            )

        if start < 0 or end < 0:
            raise ValueError(
                f"invalid page range: {part}"
            )

        if end > page_count:
            raise ValueError(
                f"page range {part} "
                f"is outside the PDF page range"
            )

        pages.extend(
            range(
                start,
                end + 1,
            )
        )

    return pages


# ----------------------------------------------------------------------
# Page handling
# ----------------------------------------------------------------------

def resolve_pdf_page_number(
        page_number,
        page_count,
    ):
    """
    Convert a user-facing page number to a zero-based PyMuPDF index.

    Positive numbers are one-based:

        1   -> first page
        2   -> second page
        123 -> page 123

    Negative numbers count backwards:

        -1 -> last page
        -2 -> second-to-last page

    Zero is a logical/synthetic page and must be handled by the
    caller. It is not an original PDF page.
    """

    if page_number == 0:
        raise ValueError(
            "page zero is a logical page and has no original PDF index"
        )

    if page_number > 0:
        page_index = page_number - 1

    else:
        page_index = (
            page_count + page_number
        )

    if not 0 <= page_index < page_count:
        raise ValueError(
            f"--zero-page {page_number} "
            f"is outside the PDF page range"
        )

    return page_index


def filename_of_page(page_num, config, extension=None) -> str:
    """
    return the zero-padded filename of this page

    example: 1 -> "001.tiff"
    """
    if extension is None:
        extension = f".{config.scan_format}"
    return f"{page_num:0{config.page_num_width}d}{extension}"



# parse old bash configs
# 030-measure-page-size.txt
# 050-measure-crop-size.txt

def load_bash_config(config_path, base_config=None):

    if debug_load_config:
        print(f"loading bash config: {config_path}")

    _ARITHMETIC = re.compile(r"^\$\(\((.*?)\)\)$")

    _OPERATORS = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.FloorDiv: operator.floordiv,
        ast.Mod: operator.mod,
    }


    def eval_arithmetic(expr, config):
        tree = ast.parse(expr, mode="eval")

        def evaluate(node):
            if isinstance(node, ast.Expression):
                return evaluate(node.body)

            if isinstance(node, ast.Constant) and isinstance(node.value, int):
                return node.value

            if isinstance(node, ast.Name):
                try:
                    return getattr(config, node.id)
                except AttributeError:
                    raise ValueError(f"Unknown variable: {node.id}")

            if isinstance(node, ast.BinOp) and type(node.op) in _OPERATORS:
                return _OPERATORS[type(node.op)](
                    evaluate(node.left),
                    evaluate(node.right),
                )

            if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
                return -evaluate(node.operand)

            raise ValueError(f"Unsupported expression: {ast.dump(node)}")

        return evaluate(tree)


    def parse_value(value, config):
        value = value.strip()

        # Quoted string
        if len(value) >= 2 and value[0] == value[-1] == '"':
            return value[1:-1]

        if len(value) >= 2 and value[0] == value[-1] == "'":
            return value[1:-1]

        # Bash arithmetic expression: $((...))
        match = _ARITHMETIC.fullmatch(value)
        if match:
            return eval_arithmetic(match.group(1), config)

        # Integer
        if re.fullmatch(r"-?\d+", value):
            return int(value)

        # Plain string
        return value

    config = SimpleNamespace()

    with open(config_path, encoding="utf-8") as f:
        for lineno, line in enumerate(f, 1):
            line = line.strip()

            if not line or line.startswith("#"):
                continue

            match = re.fullmatch(r"([A-Za-z_][A-Za-z0-9_]*)=(.*)", line)
            if not match:
                raise ValueError(
                    f"{config_path}:{lineno}: invalid line: {line!r}"
                )

            name, value = match.groups()
            setattr(config, name, parse_value(value, config))

    if debug_load_config:
        for key in dir(config):
            if key[0] == "_": continue
            val = getattr(config, key)
            print(f"{old_config_path_030_txt}: {key}={val!r}")

    if base_config:
        # merge configs
        for key in dir(config):
            if key[0] == "_": continue
            val = getattr(config, key)
            if debug_load_config:
                if hasattr(base_config, key) and getattr(base_config, key) != val:
                    print(f"replacing config: {key}={val!r}")
                else:
                    print(f"merging config: {key}={val!r}")
            setattr(base_config, key, val)
        config = base_config

    return config
