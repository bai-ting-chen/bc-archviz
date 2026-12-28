"""How scars.png is divided, for the script that makes it (prepare/prepare_scars.py), for the shader (own_scars.py) and for the draw of a
stand (stand/bark_values.py)."""
COLUMNS, ROWS = 4, 2
CELL_REACH = 1.25                       # half width of a cell, in half sizes of its scar
NAMES = "a", "b"                        # a tree of a stand carries at most these two
