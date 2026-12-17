"""Run the drone simulation: read the map, find the paths and display."""

from py_game import Draw
from get_data import GetData, Graph, Algo
import sheduler
import parsing
import sys

Stock = dict[tuple[str, str], tuple[int, int]]

if __name__ == "__main__":
    stockdata: list[list[Stock]]
    position_moves: list[tuple[list[str], int]]
    try:
        getdata = GetData(parsing.ParsingProject().parse_file(sys.argv[-1]))
        info = Graph(getdata)
        end = info.end_hub["name"]
        start = info.start_hub["name"]
        nb_drones = info.nb_drones["nb_drones"]
        path = Algo().loading(info, getdata)
        shedule = sheduler.Shedule().position_moves(
            nb_drones,
            path,
            info.graph_max_drones(),
            info.graph_max_link(),
            end,
            info
        )
        Draw().loadings(shedule, info)
        position_moves, stockdata, turn = shedule
        sheduler.Shedule().show_turn(turn)
    except (FileNotFoundError, KeyboardInterrupt) as e:
        print(e)
        sys.exit(0)
