import os
import numpy as np

from bokeh.plotting import figure
from bokeh.layouts import column, row
from bokeh.models import (
    Slider,
    ColumnDataSource,
    Div,
    LinearColorMapper,
    Select,
    Button,
    HoverTool
)
from bokeh.io import curdoc

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
# METHOD_DIR = HERE.parent / "my_method"
METHOD_DIR = HERE.parent / "PL_reduction_tools"
sys.path.insert(0, str(METHOD_DIR))

from coupling_map import Skeleton, Spectral_Coupling_Map

from data_loader import DataLoader
from frame_cache import FrameCache

import argparse
import configparser

# add config file argument
parser = argparse.ArgumentParser(description="Coupling Map Viewer")
parser.add_argument("config_file", type=str, default="config.ini", help="Path to config file")
args = parser.parse_args()

# Load config file
config = configparser.ConfigParser()
config.read(args.config_file)



# ----------------------------
# configuration
# ----------------------------

PSF_WINDOW = 20
CACHE_SIZE = 100

COUPLING_MAP_PORT = 4
WAVE_INDEX = 1108

PL_XMIN = 700
PL_XMAX = 1400
PL_YMIN = 0
PL_YMAX = 950


CM_SKEL_DIR = config['CouplingMaps']['skeleton_dir']
CM_FILE = os.path.join(CM_SKEL_DIR, 'cm_skeleton.json')
CM_DIR = config['CouplingMaps']['maps_dir']

SYNCED_FP_DIR = config['FP']['synced_dir']
PL_IMAGE_DIR = config['PL']['image_dir']


# ----------------------------
# load skeleton
# ----------------------------

skel = Skeleton.load_json(CM_FILE)
Nx = skel.Nx
Ny = skel.Ny
cx, cy = skel.center


# ----------------------------
# coupling map
# ----------------------------

cm = Spectral_Coupling_Map.readfrom(
    os.path.join(CM_DIR, f"coupling_map_port{COUPLING_MAP_PORT:02d}.fits")
)

coupling_map = cm[WAVE_INDEX]
coupling_map -= np.nanmin(coupling_map)
coupling_map /= np.nanmax(coupling_map)


# ----------------------------
# loader + cache
# ----------------------------

loader = DataLoader(
    skel,
    synced_dir=SYNCED_FP_DIR,
    pl_dir=PL_IMAGE_DIR,
    metric="gaussian",
    psf_crop=PSF_WINDOW,
    cx=cx,
    cy=cy
)

cache = FrameCache(CACHE_SIZE)


# ----------------------------
# data sources
# ----------------------------

psf_source = ColumnDataSource(dict(image=[np.zeros((PSF_WINDOW, PSF_WINDOW))]))

pl_height = PL_YMAX - PL_YMIN
pl_width = PL_XMAX - PL_XMIN

pl_source = ColumnDataSource(dict(image=[np.zeros((pl_height, pl_width))]))

cm_source = ColumnDataSource(dict(image=[coupling_map]))
bin_source = ColumnDataSource(dict(x=[0], y=[0]))


# ----------------------------
# color mappers
# ----------------------------

psf_mapper = LinearColorMapper(palette="Greys256", low=0, high=1)
pl_mapper = LinearColorMapper(palette="Greys256", low=0, high=1)
cm_mapper = LinearColorMapper(palette="Viridis256", low=0, high=1)


# ----------------------------
# figures
# ----------------------------

psf_fig = figure(
    width=350,
    height=350,
    sizing_mode="stretch_both",
    title="PSF Frame",
    tools="pan,wheel_zoom,reset",
    match_aspect=True
)

psf_fig.image(
    image="image",
    source=psf_source,
    x=0,
    y=0,
    dw=PSF_WINDOW,
    dh=PSF_WINDOW,
    color_mapper=psf_mapper
)

pl_fig = figure(
    width=350,
    height=350,
    sizing_mode="stretch_both",
    title="PL Frame",
    tools="pan,wheel_zoom,reset",
    match_aspect=True
)

pl_fig.image(
    image="image",
    source=pl_source,
    x=PL_XMIN,
    y=PL_YMIN,
    dw=pl_width,
    dh=pl_height,
    color_mapper=pl_mapper
)

cm_fig = figure(
    width=350, 
    height=350, 
    title="Coupling Map",
    sizing_mode="stretch_both", 
    match_aspect=True,
)

cm_fig.image(
    image="image",
    source=cm_source,
    x=0,
    y=0,
    dw=Nx,
    dh=Ny,
    color_mapper=cm_mapper
)

cm_fig.rect(
    x="x",
    y="y",
    width=1,
    height=1,
    source=bin_source,
    line_color="red",
    fill_alpha=0
)


# ----------------------------
# hover pixel inspector
# ----------------------------

# hover = HoverTool(
#     tooltips=[("x", "$x"), ("y", "$y"), ("value", "@image")]
# )

# pl_fig.add_tools(hover)


# ----------------------------
# sliders
# ----------------------------

slider_x = Slider(start=0, end=Nx-1, step=1, value=Nx//2, title="PSF Bin X")
slider_y = Slider(start=0, end=Ny-1, step=1, value=Nx//2, title="PSF Bin Y")
slider_t = Slider(start=0, end=0, step=1, value=0, title="Frame")

psf_vmin_slider = Slider(start=0, end=1, value=0, step=0.01, title="PSF vmin")
psf_vmax_slider = Slider(start=0, end=1, value=1, step=0.01, title="PSF vmax")

pl_vmin_slider = Slider(start=0, end=1000, value=0, step=1, title="PL vmin")
pl_vmax_slider = Slider(start=0, end=1000, value=100, step=1, title="PL vmax")


# ----------------------------
# DS9-like controls
# ----------------------------

stretch_select = Select(
    title="Stretch",
    value="linear",
    options=["linear", "log", "sqrt"]
)

palette_select = Select(
    title="Colormap",
    value="Greys256",
    options=["Greys256", "Viridis256", "Inferno256", "Magma256"]
)

autoscale_button = Button(label="Auto scale (99.5%)", button_type="success")


status = Div(text="Ready")


# ----------------------------
# stretch functions
# ----------------------------

def apply_stretch(image):

    mode = stretch_select.value

    if mode == "log":
        image = np.log1p(image - image.min())

    elif mode == "sqrt":
        image = np.sqrt(np.clip(image - image.min(), 0, None))

    return image


# ----------------------------
# frame loading
# ----------------------------

current_pl = None
current_psf = None


def load_current_frame():

    global current_pl, current_psf

    bx = slider_x.value
    by = slider_y.value
    t = slider_t.value

    key = (bx, by, t)

    frame = cache.get(key)

    if frame is None:

        frames = loader.get_frames(bx, by)

        if len(frames) == 0:
            return

        psf, pl = loader.load_frame(bx, by, t)

        frame = (psf, pl)

        cache.put(key, frame)

    psf, pl = frame

    pl = pl[PL_YMIN:PL_YMAX, PL_XMIN:PL_XMAX]

    current_psf = psf
    current_pl = pl

    psf_disp = apply_stretch(psf)
    pl_disp = apply_stretch(pl)

    psf_source.data = dict(image=[psf_disp])
    pl_source.data = dict(image=[pl_disp])

    # fix scaling
    psf_mapper.low = np.nanmin(psf_disp)
    psf_mapper.high = np.nanmax(psf_disp)

    pl_mapper.low = np.nanmin(pl_disp)
    pl_mapper.high = np.nanmax(pl_disp)

    bin_source.data = dict(x=[bx + 0.5], y=[by + 0.5])

    status.text = f"bin=({bx},{by}) frame={t}"


# ----------------------------
# auto scaling
# ----------------------------

def autoscale():

    if current_pl is None:
        return

    vmin, vmax = np.percentile(current_pl, [0.5, 99.5])

    pl_vmin_slider.value = vmin
    pl_vmax_slider.value = vmax

    pl_mapper.low = vmin
    pl_mapper.high = vmax


autoscale_button.on_click(autoscale)


# ----------------------------
# callbacks
# ----------------------------

def update_frame(attr, old, new):
    load_current_frame()


def update_bin(attr, old, new):

    bx = slider_x.value
    by = slider_y.value

    frames = loader.get_frames(bx, by)

    if len(frames) == 0:
        slider_t.end = 0
        slider_t.value = 0
    else:
        slider_t.end = len(frames) - 1
        slider_t.value = 0

    load_current_frame()


def update_psf_vmin(attr, old, new):
    psf_mapper.low = new


def update_psf_vmax(attr, old, new):
    psf_mapper.high = new


def update_pl_vmin(attr, old, new):
    pl_mapper.low = new


def update_pl_vmax(attr, old, new):
    pl_mapper.high = new


def update_palette(attr, old, new):
    psf_mapper.palette = new
    pl_mapper.palette = new


slider_x.on_change("value", update_bin)
slider_y.on_change("value", update_bin)
slider_t.on_change("value", update_frame)

psf_vmin_slider.on_change("value", update_psf_vmin)
psf_vmax_slider.on_change("value", update_psf_vmax)

pl_vmin_slider.on_change("value", update_pl_vmin)
pl_vmax_slider.on_change("value", update_pl_vmax)

palette_select.on_change("value", update_palette)
stretch_select.on_change("value", update_frame)


# ----------------------------
# keyboard navigation
# ----------------------------

curdoc().template_variables["extra_js"] = """

document.addEventListener('keydown', function(event){

const slider = Bokeh.documents[0].get_model_by_name("frame_slider")

if(event.key === "ArrowRight"){ slider.value += 1 }
if(event.key === "ArrowLeft"){ slider.value -= 1 }

})
"""

slider_t.name = "frame_slider"


# ----------------------------
# layout cleanup (clean, compact)
# ----------------------------

# Top row: images
images_row = row(
    psf_fig, pl_fig, cm_fig,
    sizing_mode="stretch_both"
)

# make each figure scale proportionally
psf_fig.sizing_mode = "stretch_both"
pl_fig.sizing_mode = "stretch_both"
cm_fig.sizing_mode = "stretch_both"

# Bottom row 1: frame sliders
frame_sliders = column(
    Div(text="<b>Frame Selection</b>"),
    slider_x,
    slider_y,
    slider_t,
)

# Bottom row 2: PSF sliders
psf_sliders = column(
    Div(text="<b>PSF Intensity</b>"),
    psf_vmin_slider,
    psf_vmax_slider,
)

# Bottom row 3: PL sliders + autoscale
pl_sliders = column(
    Div(text="<b>PL Intensity</b>"),
    pl_vmin_slider,
    pl_vmax_slider,
    autoscale_button,
)

# Bottom row 4: stretch & palette
display_options = row(
    stretch_select,
    palette_select
)

# Combine bottom controls
controls_row = row(frame_sliders, psf_sliders, pl_sliders)

# Final layout
layout = column(
    images_row,
    controls_row,
    display_options,
    status, 
    sizing_mode="stretch_both"
)

curdoc().add_root(layout)

update_bin(None, None, None)