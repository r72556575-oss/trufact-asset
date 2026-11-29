"""TechCM Creative: one offline Python toolkit behind all four 2D styles (water, documentary, stickman, empire)."""
from .core import *          # noqa: F401,F403  motion maths, drawing, text, camera, finish
from .core import cairo, np  # noqa: F401
from .film import Film       # noqa: F401
from .timing import Timing   # noqa: F401
