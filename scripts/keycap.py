#!/usr/bin/env python3

"""
Contains the Keycap class which makes it easy to script the generation of
keycaps using the Keycap Playground.

.. note::

    Works on Windows, Linux and macOS.  OpenSCAD needs differently quoted
    command lines depending on the shell (CMD on Windows, sh/bash
    everywhere else), so `str(keycap)` builds the right one for the OS it's
    running on:

    * Windows: see `Keycap._windows_command()` (CMD quoting/escaping)
    * Linux/macOS: see `Keycap._posix_command()` (the original Keycap
      Playground behaviour, including optional colorscad.sh support)

    https://en.wikibooks.org/wiki/OpenSCAD_User_Manual/Using_OpenSCAD_in_a_command_line_environment

"""

import os
import re
import json
import shlex
import shutil
import sys
from pathlib import Path

IS_WINDOWS = os.name == "nt"

# Where keycap_playground.scad lives (one directory up from this file)
DEFAULT_PLAYGROUND_PATH = Path(__file__).resolve().parent.parent / "keycap_playground.scad"


def decode_unicode_escapes(legend):
    """
    Turns OpenSCAD-style unicode escapes written into a legend (e.g.
    '\\u0022' for " or '\\u005c' for a backslash, which is how the scripts
    spell characters that are awkward to pass through Windows CMD) into the
    real characters so they can be quoted normally on Linux/macOS.
    """
    legend = re.sub(r"\\U([0-9a-fA-F]{6})", lambda m: chr(int(m[1], 16)), legend)
    return re.sub(r"\\u([0-9a-fA-F]{4})", lambda m: chr(int(m[1], 16)), legend)


def default_openscad_path():
    """
    Returns a sensible default path to the OpenSCAD executable for this OS.
    The scripts let you override it with their OPENSCAD_PATH setting.
    """
    if IS_WINDOWS:
        # NOTE: The quotes are part of the path on purpose (CMD needs them
        #       because of the spaces).
        return Path('"C:/Program Files/OpenSCAD (Nightly)/openscad.exe"')
    for name in ("openscad-nightly", "openscad"):
        found = shutil.which(name)
        if found:
            return Path(found)
    if sys.platform == "darwin":
        return Path("/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD")
    return Path("/usr/bin/openscad")

KEY_UNIT = 19.05 # Square that makes up the entire space of a key
BETWEENSPACE = 0.8 # Space between keycaps

def format_list_for_openscad_fonts(values):
    return "[" + ", ".join(f'\\\"{v}\\\"' for v in values) + "]"

def format_list_for_openscad_legends(values):
    """
    Formats a list for OpenSCAD syntax with proper escaping for Windows CMD.
    Always prepends a backslash before each legend value.
    Handles special cases for quotes, ampersand, lt and gt signs.
    Would love to get backslashes working but CMD interprets doubble backslashes as a UNC path. 
    """
    
    # If legends are empty or all blank, return empty string
    if not values or all(v.strip() == "" for v in values):
        return
    
    out = "["
    for i, v in enumerate(values):
        # Handle single quote
        if v == "'":
            out += "\\\"'\\\""
        else:
            # Escape backslashes inside the value
            escaped = v.replace("\\", "\\\\")
            # Escape CMD control characters
            for ch in ["&", "<", ">"]:
                escaped = escaped.replace(ch, f"^{ch}")
            # Wrap in escaped quotes for CMD
            out += f'\\\"{escaped}\\\"'
        if i < len(values) - 1:
            out += ", "
    out += "]"
    return out



class OpenSCADException(Exception):
    """
    Raised when OpenSCAD can't be found or it's not working correctly.
    """
    pass

class ColorscadException(Exception):
    """
    Raised when colorscad.sh can't be found or it's not working correctly.
    """
    pass

class Keycap(object):
    """
    A convenient abstraction for specifying a keycap's details.  The most useful
    way to use this class is to subclass it to make your own "base" class
    containing our kecap's parameters.  Example::

        class KeycapBase(Keycap):
        '''
        Base keycap definitions for keycaps using Gotham Rounded.
        '''
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.key_profile = "gem"
            self.key_rotation = [0,108.6,90]
            self.wall_thickness = 0.45*2.25
            self.uniform_wall_thickness = True
            self.stem_inside_tolerance = 0.15
            self.stem_sides_wall_thickness = 0.8; # Thick (good sound/feel)
            self.fonts = [
                "Gotham Rounded:style=Bold", # Main legend
                "Gotham Rounded:style=Bold", # Secondary (top right)
                "Arial Black:style=Regular", # Front-facing
            ]
            self.font_sizes = [
                5.5, # Regular legend (lower left)
                4, # Gotham Rounded second legend (top right)
                4, # Front legend
            ]
            self.trans = [
                [-3,-2.6,2], # Lower left corner Gotham Rounded
                [3.5,3,1], # Top right Gotham Rounded
                [0.15,-3,2], # Front legend
            ]
            self.rotation = [
                [0,-20,0], # -20 here to match the layer lines when printing
                [0,-20,0],
                [68,0,0], # Front-facing legends need a lot of rotation
            ]
            self.postinit(**kwargs)

    The call to `self.postinit(**kwargs)` is important if you want to be able
    to override things in `KeycapBase()` by passing them via arguments like so::

        tilde = KeycapBase(name="tilde", legends=["`", "", "~"])

    To actually generate a keycap you can use something like this::

        from subprocess import getstatusoutput
        retcode, output = getstatusoutput(str(tilde))
    """
    def __init__(self,
            name=None,
            render=["keycap", "stem"],
            key_profile="riskeycap",
            key_length=KEY_UNIT-BETWEENSPACE,
            key_width=KEY_UNIT-BETWEENSPACE,
            key_rotation=[0,0,0],
            key_height=8,
            key_top_difference=5,
            key_top_x=0,
            key_top_y=0,
            wall_thickness=0.45*2.5,
            dish_thickness=1.0,
            dish_type="cylinder",
            dish_x=0,
            dish_y=0,
            dish_z=0,
            dish_depth=1,
            dish_invert=False,
            dish_invert_division_x=4,
            dish_invert_division_y=1,
            dish_tilt=0,
            dish_tilt_curve=True,
            dish_fn=256,
            dish_corner_fn=64,
            uniform_wall_thickness=True,
            polygon_layers=10,
            polygon_layer_rotation=0,
            polygon_edges=4,
            polygon_rotation=True,
            corner_radius=1,
            corner_radius_curve=3,
            stem_type="box_cherry",
            stem_height=4,
            stem_top_thickness=0.5,
            stem_inset=1,
            stem_inside_tolerance=0.2,
            stem_outside_tolerance_x=0.05,
            stem_outside_tolerance_y=0.05,
            stem_side_supports=[0,0,0,0],
            stem_locations=[[0,0,0]],
            stem_sides_wall_thickness=0.65,
            stem_snap_fit=False,
            stem_walls_inset=1.05,
            stem_walls_tolerance=0.2,
            homing_dot_length=0, # 0 means no "dot"
            homing_dot_width=1,
            homing_dot_x=0,
            homing_dot_y=-2,
            homing_dot_z=-0.35, # How far it sticks out
            legends=[""],
            fonts=[], font_sizes=[],
            trans=[[0,0,0]], trans2=[[0,0,0]],
            rotation=[[0,0,0]], rotation2=[[0,0,0]],
            scale=[[1,1,1]], underset=[[0,0,0]],
            legend_carved=False,
            keycap_playground_path=Path("./keycap_playground.scad"),
            file_type="3mf",
            openscad_path=None,
            colorscad_path=None,
            openscad_args="",
            output_path=Path(".")):
        self.name = name
        self.output_path = output_path
        self.render = render
        self.key_height = key_height
        self.key_length = key_length
        self.key_width = key_width
        self.key_profile = key_profile
        self.key_top_difference = key_top_difference
        self.key_top_x = key_top_x
        self.key_top_y = key_top_y
        if not self.name:
            if legends and legends[0]:
                self.name = legends[0]
            else:
                self.name = "keycap"
        self.key_rotation = key_rotation
        self.wall_thickness = wall_thickness
        self.dish_thickness = dish_thickness
        self.dish_invert = dish_invert
        self.dish_invert_division_x = dish_invert_division_x
        self.dish_invert_division_y = dish_invert_division_y
        self.dish_type = dish_type
        self.dish_x = dish_x
        self.dish_y = dish_y
        self.dish_z = dish_z
        self.dish_depth = dish_depth
        self.dish_tilt = dish_tilt
        self.dish_tilt_curve = dish_tilt_curve
        self.dish_fn = dish_fn
        self.dish_corner_fn = dish_corner_fn
        self.uniform_wall_thickness = uniform_wall_thickness
        self.polygon_layers = polygon_layers
        self.polygon_layer_rotation = polygon_layer_rotation
        self.polygon_edges = polygon_edges
        self.polygon_rotation = polygon_rotation
        self.corner_radius = corner_radius
        self.corner_radius_curve = corner_radius_curve
        self.stem_type = stem_type
        self.stem_height = stem_height
        self.stem_top_thickness = stem_top_thickness
        self.stem_inset = stem_inset
        self.stem_inside_tolerance = stem_inside_tolerance
        self.stem_outside_tolerance_x = stem_outside_tolerance_x
        self.stem_outside_tolerance_y = stem_outside_tolerance_y
        self.stem_locations = stem_locations
        self.stem_side_supports = stem_side_supports
        self.stem_sides_wall_thickness = stem_sides_wall_thickness
        self.stem_snap_fit = stem_snap_fit
        self.stem_walls_inset = stem_walls_inset
        self.stem_walls_tolerance = stem_walls_tolerance
        self.homing_dot_length = homing_dot_length
        self.homing_dot_width = homing_dot_width
        self.homing_dot_x = homing_dot_x
        self.homing_dot_y = homing_dot_y
        self.homing_dot_z = homing_dot_z
        self.legends = legends
        self.fonts = fonts
        self.font_sizes = font_sizes
        self.trans = trans
        self.trans2 = trans2
        self.rotation = rotation
        self.rotation2 = rotation2
        self.scale = scale
        self.underset = underset
        self.legend_carved = legend_carved
        self.file_type = file_type
        self.keycap_playground_path = keycap_playground_path
        self.colorscad_path = colorscad_path
        self.openscad_path = openscad_path or default_openscad_path()
        # Extra command line arguments for OpenSCAD e.g. "--backend=manifold"
        # (2024+ snapshots) or "--enable=fast-csg" (2022/2023 snapshots)
        self.openscad_args = openscad_args

    def __repr__(self):
        return f"""
        name: {self.name}
        render: {self.render}
        key_profile: {self.key_profile}
        legends: {self.legends}
        trans: {self.trans}
        trans2: {self.trans2}
        rotation: {self.rotation}
        rotation2: {self.rotation2}
        scale: {self.scale}
        underset: {self.underset}"""

    def __str__(self):
        """
        Returns the OpenSCAD command line to use to generate this keycap
        (formatted for CMD on Windows and for sh/bash everywhere else).
        """
        if IS_WINDOWS:
            return self._windows_command()
        return self._posix_command()

    def _windows_command(self):
        """
        Returns the OpenSCAD command line formatted for Windows CMD.
        """

        openscad_args = f"{self.openscad_args} " if self.openscad_args else ""
        first_part = (
            f"{self.openscad_path} {openscad_args}-o "
            f"\"{os.path.join(self.output_path, f'{self.name}.{self.file_type}')}\" -D \""
        )
        # NOTE: colorscad.sh (multi-material via separate renders) is a
        #       Linux/macOS tool; see _posix_command().  On Windows use the
        #       "multi-material" render mode in keycap_playground.scad instead.
        return (
            f"{first_part}"
            f"RENDER={format_list_for_openscad_legends(self.render)}; "
            f"KEY_PROFILE=\\\"{self.key_profile}\\\"; "
            f"KEY_LENGTH={round(self.key_length, 2)}; "
            f"KEY_WIDTH={round(self.key_width, 2)}; "
            f"KEY_TOP_DIFFERENCE={self.key_top_difference}; "
            f"KEY_ROTATION={self.key_rotation}; "
            f"KEY_HEIGHT={self.key_height}; "
            f"KEY_TOP_X={self.key_top_x}; "
            f"KEY_TOP_Y={self.key_top_y}; "
            f"WALL_THICKNESS={self.wall_thickness}; "
            f"UNIFORM_WALL_THICKNESS={str(self.uniform_wall_thickness).lower()}; "
            f"DISH_THICKNESS={self.dish_thickness}; "
            f"DISH_INVERT={str(self.dish_invert).lower()}; "
            f"DISH_INVERT_DIVISION_X={self.dish_invert_division_x}; "
            f"DISH_INVERT_DIVISION_Y={self.dish_invert_division_y}; "
            f"DISH_TYPE=\\\"{self.dish_type}\\\"; "
            f"DISH_DEPTH={self.dish_depth}; "
            f"DISH_X={self.dish_x}; "
            f"DISH_Y={self.dish_y}; "
            f"DISH_Z={self.dish_z}; "
            f"DISH_TILT={self.dish_tilt}; "
            f"DISH_TILT_CURVE={str(self.dish_tilt_curve).lower()}; "
            f"DISH_FN={self.dish_fn}; "
            f"DISH_CORNER_FN={self.dish_corner_fn}; "
            f"POLYGON_LAYERS={self.polygon_layers}; "
            f"POLYGON_LAYER_ROTATION={self.polygon_layer_rotation}; "
            f"POLYGON_EDGES={self.polygon_edges}; "
            f"POLYGON_ROTATION={str(self.polygon_rotation).lower()}; "
            f"CORNER_RADIUS={self.corner_radius}; "
            f"CORNER_RADIUS_CURVE={self.corner_radius_curve}; "
            f"STEM_TYPE=\\\"{self.stem_type}\\\"; "
            f"STEM_HEIGHT={self.stem_height}; "
            f"STEM_TOP_THICKNESS={self.stem_top_thickness}; "
            f"STEM_INSET={self.stem_inset}; "
            f"STEM_INSIDE_TOLERANCE={self.stem_inside_tolerance}; "
            f"STEM_OUTSIDE_TOLERANCE_X={self.stem_outside_tolerance_x}; "
            f"STEM_OUTSIDE_TOLERANCE_Y={self.stem_outside_tolerance_y}; "
            f"STEM_SIDE_SUPPORTS={self.stem_side_supports}; "
            f"STEM_SIDES_WALL_THICKNESS={self.stem_sides_wall_thickness}; "
            f"STEM_LOCATIONS={self.stem_locations}; "
            f"STEM_SNAP_FIT={str(self.stem_snap_fit).lower()}; "
            f"STEM_WALLS_INSET={self.stem_walls_inset}; "
            f"STEM_WALLS_TOLERANCE={self.stem_walls_tolerance}; "
            f"HOMING_DOT_LENGTH={self.homing_dot_length}; "
            f"HOMING_DOT_WIDTH={self.homing_dot_width}; "
            f"HOMING_DOT_X={self.homing_dot_x}; "
            f"HOMING_DOT_Y={self.homing_dot_y}; "
            f"HOMING_DOT_Z={self.homing_dot_z}; "
            f"LEGENDS={format_list_for_openscad_legends(self.legends)}; "
            f"LEGEND_FONTS={format_list_for_openscad_fonts(self.fonts)}; "
            f"LEGEND_FONT_SIZES={self.font_sizes}; "
            f"LEGEND_TRANS={self.trans}; "
            f"LEGEND_TRANS2={self.trans2}; "
            f"LEGEND_ROTATION={self.rotation}; "
            f"LEGEND_ROTATION2={self.rotation2}; "
            f"LEGEND_SCALE={self.scale}; "
            f"LEGEND_UNDERSET={self.underset}; \" "
            f"{os.path.join(os.path.dirname(__file__), '..', 'keycap_playground.scad')}"
            #f"{last_part}" #Kept in if i get around to fixing Colorscad

        )

    def _openscad_variables(self, render):
        """
        Returns all the `NAME=value;` assignments for OpenSCAD's -D option as
        a single string, using OpenSCAD syntax (json.dumps() produces valid
        OpenSCAD strings/booleans, including escaped quotes and backslashes).
        """
        def q(value):
            return json.dumps(value, ensure_ascii=False)
        return (
            f"RENDER={q(render)}; "
            f"KEY_PROFILE={q(self.key_profile)}; "
            f"KEY_LENGTH={round(self.key_length, 2)}; "
            f"KEY_WIDTH={round(self.key_width, 2)}; "
            f"KEY_TOP_DIFFERENCE={self.key_top_difference}; "
            f"KEY_ROTATION={self.key_rotation}; "
            f"KEY_HEIGHT={self.key_height}; "
            f"KEY_TOP_X={self.key_top_x}; "
            f"KEY_TOP_Y={self.key_top_y}; "
            f"WALL_THICKNESS={self.wall_thickness}; "
            f"UNIFORM_WALL_THICKNESS={q(self.uniform_wall_thickness)}; "
            f"DISH_THICKNESS={self.dish_thickness}; "
            f"DISH_INVERT={q(self.dish_invert)}; "
            f"DISH_INVERT_DIVISION_X={self.dish_invert_division_x}; "
            f"DISH_INVERT_DIVISION_Y={self.dish_invert_division_y}; "
            f"DISH_TYPE={q(self.dish_type)}; "
            f"DISH_DEPTH={self.dish_depth}; "
            f"DISH_X={self.dish_x}; "
            f"DISH_Y={self.dish_y}; "
            f"DISH_Z={self.dish_z}; "
            f"DISH_TILT={self.dish_tilt}; "
            f"DISH_TILT_CURVE={q(self.dish_tilt_curve)}; "
            f"DISH_FN={self.dish_fn}; "
            f"DISH_CORNER_FN={self.dish_corner_fn}; "
            f"POLYGON_LAYERS={self.polygon_layers}; "
            f"POLYGON_LAYER_ROTATION={self.polygon_layer_rotation}; "
            f"POLYGON_EDGES={self.polygon_edges}; "
            f"POLYGON_ROTATION={q(self.polygon_rotation)}; "
            f"CORNER_RADIUS={self.corner_radius}; "
            f"CORNER_RADIUS_CURVE={self.corner_radius_curve}; "
            f"STEM_TYPE={q(self.stem_type)}; "
            f"STEM_HEIGHT={self.stem_height}; "
            f"STEM_TOP_THICKNESS={self.stem_top_thickness}; "
            f"STEM_INSET={self.stem_inset}; "
            f"STEM_INSIDE_TOLERANCE={self.stem_inside_tolerance}; "
            f"STEM_OUTSIDE_TOLERANCE_X={self.stem_outside_tolerance_x}; "
            f"STEM_OUTSIDE_TOLERANCE_Y={self.stem_outside_tolerance_y}; "
            f"STEM_SIDE_SUPPORTS={self.stem_side_supports}; "
            f"STEM_SIDES_WALL_THICKNESS={self.stem_sides_wall_thickness}; "
            f"STEM_LOCATIONS={self.stem_locations}; "
            f"STEM_SNAP_FIT={q(self.stem_snap_fit)}; "
            f"STEM_WALLS_INSET={self.stem_walls_inset}; "
            f"STEM_WALLS_TOLERANCE={self.stem_walls_tolerance}; "
            f"HOMING_DOT_LENGTH={self.homing_dot_length}; "
            f"HOMING_DOT_WIDTH={self.homing_dot_width}; "
            f"HOMING_DOT_X={self.homing_dot_x}; "
            f"HOMING_DOT_Y={self.homing_dot_y}; "
            f"HOMING_DOT_Z={self.homing_dot_z}; "
            f"LEGENDS={q([decode_unicode_escapes(l) for l in self.legends])}; "
            f"LEGEND_FONTS={q(self.fonts)}; "
            f"LEGEND_FONT_SIZES={self.font_sizes}; "
            f"LEGEND_TRANS={self.trans}; "
            f"LEGEND_TRANS2={self.trans2}; "
            f"LEGEND_ROTATION={self.rotation}; "
            f"LEGEND_ROTATION2={self.rotation2}; "
            f"LEGEND_SCALE={self.scale}; "
            f"LEGEND_UNDERSET={self.underset}; "
            f"LEGEND_CARVED={q(self.legend_carved)}; "
            # NOTE: The original Keycap Playground duplicated RENDER at the
            #       end "for it to work properly"; kept for compatibility.
            f"RENDER={q(render)};"
        )

    def _playground_path(self):
        """
        Path to keycap_playground.scad: the configured one if it exists
        (e.g. running from the repository root, like the original scripts),
        otherwise the copy next to this scripts directory.
        """
        if self.keycap_playground_path and os.path.exists(self.keycap_playground_path):
            return Path(self.keycap_playground_path)
        return DEFAULT_PLAYGROUND_PATH

    def _use_colorscad(self):
        path = self.colorscad_path
        return bool(path) and str(path) not in ("", ".") and os.path.isfile(path)

    def _posix_command(self):
        """
        Returns the OpenSCAD command line for sh/bash (Linux, macOS, WSL...).

        Every argument is quoted with shlex.quote() so any legend works,
        including ', " and backslashes.  If `colorscad_path` points at
        colorscad.sh the keycap, stem and legends are combined into one
        multi-material file via colorscad (the original Keycap Playground
        behaviour).  colorscad needs `openscad` to be on your $PATH.
        """
        output = os.path.join(self.output_path, f"{self.name}.{self.file_type}")
        playground = self._playground_path()
        extra_args = shlex.split(self.openscad_args) if self.openscad_args else []
        render = list(self.render)
        if self._use_colorscad():
            if "legends" not in render:
                render.append("legends")
            args = [
                str(self.colorscad_path), "-i", str(playground), "-o", output,
                "--", *extra_args, "-D", self._openscad_variables(render),
            ]
            # Make sure colorscad uses the same OpenSCAD as everything else
            openscad_dir = os.path.dirname(str(self.openscad_path))
            prefix = f"PATH={shlex.quote(openscad_dir)}:\"$PATH\" " if openscad_dir else ""
            return prefix + shlex.join(args)
        args = [
            str(self.openscad_path), *extra_args, "-o", output,
            "-D", self._openscad_variables(render), str(playground),
        ]
        return shlex.join(args)

    def postinit(self, **kwargs):
        """
        Override anything passed in via kwargs
        """
        #print(f"postinit kwargs: {kwargs}")
        for k, v in kwargs.items():
            #print(f"Updating: {k}: {v}")
            self.__dict__.update({k: v})
