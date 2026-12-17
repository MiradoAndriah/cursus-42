"""Build the graph of the map and find the paths of the drones."""

import sys
from typing import Any, Optional

from parsing import Data


class NbDrone:
    """Number of drones of the simulation."""

    def __init__(self, nb_drones: str) -> None:
        """Convert the number of drones to an integer.

        Args:
            nb_drones: Number of drones read in the file.
        """
        self.nb_drones = int(nb_drones)


class Hub:
    """A hub of the map with its position and its metadata."""

    def __init__(self, name: str, x: str, y: str, metadata: str,
                 hub_type: str) -> None:
        """Store the data of a hub.

        Args:
            name: Name of the hub.
            x: X coordinate read in the file.
            y: Y coordinate read in the file.
            metadata: Metadata, for example "zone=normal max_drones=1".
            hub_type: One of "start_hub", "end_hub" or "hub".
        """
        self.name = name
        self.x = x
        self.y = y
        self.metadata = metadata
        self.hub_type = hub_type


class Connection:
    """A connection between two hubs."""

    def __init__(self, name1: str, name2: str, metadata: str) -> None:
        """Store the data of a connection.

        Args:
            name1: Name of the first hub.
            name2: Name of the second hub.
            metadata: Metadata, for example "[max_link_capacity=1]".
        """
        self.name1 = name1
        self.name2 = name2
        self.metadata = metadata


class GetData:
    """Convert the parsed file into drones, hubs and connections."""

    def __init__(self, data: Data) -> None:
        """Build the drones, the hubs and the connections.

        The missing metadata of the hubs are completed with their
        default values.

        Args:
            data: Parsed file, each key maps to a list of
                (value, line number).
        """
        valu = data["nb_drones"]
        nb, _ = valu[0]
        self.nb_drones = NbDrone(nb)

        value_start = data["start_hub"]
        content, line = value_start[0]
        tru_data = content.split()
        if len(tru_data) <= 3:
            self.start_hub = Hub(tru_data[0],
                                 tru_data[1], tru_data[2],
                                 "zone=normal color=green max_drones=1",
                                 "start_hub")
        else:
            lst_meta = self.set_zone(tru_data[3::], "start_hub")
            if len(lst_meta) == 0:
                tmp = [el.strip("[]") for el in tru_data[3::]]
                meta = " ".join(tmp)
                self.start_hub = Hub(tru_data[0],
                                     tru_data[1], tru_data[2],
                                     meta, "start_hub")
            else:
                tmp = []
                lst = []
                lst = [k.strip("[]") for k in tru_data[3::]]
                tmp = lst + lst_meta
                allmeta = " ".join(tmp)
                self.start_hub = Hub(tru_data[0], tru_data[1],
                                     tru_data[2], allmeta, "start_hub")

        value_end = data["end_hub"]
        content, line = value_end[0]
        tru_data_end = content.split()
        if len(tru_data_end) <= 3:
            self.end_hub = Hub(tru_data_end[0],
                               tru_data_end[1], tru_data_end[2],
                               "zone=normal color=red max_drones=1",
                               "end_hub")
        else:
            lst_meta = self.set_zone(tru_data_end[3::], "end_hub")
            if len(lst_meta) == 0:
                tmp = [el.strip("[]") for el in tru_data[3::]]
                meta = " ".join(tmp)
                self.end_hub = Hub(tru_data_end[0], tru_data_end[1],
                                   tru_data_end[2], meta, "end_hub")
            else:
                tmp = []
                lst = []
                lst = [k.strip("[]") for k in tru_data_end[3::]]
                tmp = lst + lst_meta
                allmeta = " ".join(tmp)
                self.end_hub = Hub(tru_data_end[0], tru_data_end[1],
                                   tru_data_end[2], allmeta, "end_hub")

        valu_hub = data.get("hub", [])
        self.hub: list[Hub] = []
        for element, line in valu_hub:
            tru_data_hub = element.split()
            if len(tru_data_hub) <= 3:
                self.hub.append(Hub(tru_data_hub[0],
                                    tru_data_hub[1], tru_data_hub[2],
                                    "zone=normal color=yellow max_drones=1",
                                    "hub"))
            else:
                lst_meta = self.set_zone(tru_data_hub[3::], "hub")
                if len(lst_meta) == 0:
                    lst = [k.strip("[]") for k in tru_data_hub[3::]]
                    self.hub.append(Hub(tru_data_hub[0], tru_data_hub[1],
                                        tru_data_hub[2], " ".join(lst),
                                        "hub"))
                else:
                    tmp = []
                    lst = []
                    lst = [k.strip("[]") for k in tru_data_hub[3::]]
                    tmp = lst + lst_meta
                    allmeta = " ".join(tmp)
                    self.hub.append(Hub(tru_data_hub[0], tru_data_hub[1],
                                        tru_data_hub[2], allmeta, "hub"))

        valu_connection = data["connection"]
        self.connection: list[Connection] = []
        for element, line in valu_connection:
            tru_data_connection = element.split()
            if len(tru_data_connection) == 1:
                result = tru_data_connection[0]
                new_data = result.split("-")
                self.connection.append(Connection(new_data[0], new_data[1],
                                                  "[max_link_capacity=1]"))
            else:
                result = tru_data_connection[0]
                new_data = result.split("-")
                res = tru_data_connection[1]
                metadata_conection = res
                self.connection.append(Connection(new_data[0], new_data[1],
                                                  metadata_conection))

    def set_zone(self, tru_data: list[str], name: str) -> list[str]:
        """Return the default metadata that are missing for a hub.

        Args:
            tru_data: Metadata words of the hub, for example
                ["[color=red", "zone=normal]"].
            name: Type of the hub: "start_hub", "end_hub" or "hub".

        Returns:
            The list of "key=value" metadata that are not in tru_data.
        """
        power1 = False
        power2 = False
        power3 = False
        lst_meta: list[str] = []
        res = tru_data
        metadata = " ".join(res)
        after = metadata.lstrip("[").rstrip("]")
        tmp = after.split()
        lst: list[str] = []
        for el in tmp:
            lstmp = el.split("=")
            lst.append(lstmp[0])
        for element in lst:
            if element == "zone":
                power1 = True
            if element == "color":
                power2 = True
            if element == "max_drones":
                power3 = True
        if not power1:
            lst_meta.append("zone=normal")
        if not power2 and name == "start_hub":
            lst_meta.append("color=green")
        if not power2 and name == "end_hub":
            lst_meta.append("color=red")
        if not power2 and name == "hub":
            lst_meta.append("color=orange")
        if not power3:
            lst_meta.append("max_drones=1")
        return lst_meta


class Graph:
    """Graph of the map: hubs, connections and their capacities."""

    def __init__(self, map: GetData) -> None:
        """Convert the objects of the map into dicts.

        Args:
            map: The drones, the hubs and the connections of the map.
        """
        self.nb_drones = vars(map.nb_drones)
        self.start_hub = vars(map.start_hub)
        self.end_hub = vars(map.end_hub)
        self.hub = self.res_hub(map.hub)
        self.connection = self.res_connection(map.connection)

    def res_hub(self, data: list[Hub]) -> list[dict[str, Any]]:
        """Convert the hubs into dicts.

        Args:
            data: List of hubs.

        Returns:
            The attributes of each hub as a dict.
        """
        tmp: list[dict[str, Any]] = []
        for element in data:
            tmp.append(vars(element))
        return tmp

    def res_connection(
            self, data: list[Connection]) -> list[dict[str, Any]]:
        """Convert the connections into dicts.

        Args:
            data: List of connections.

        Returns:
            The attributes of each connection as a dict.
        """
        tmp: list[dict[str, Any]] = []
        for element in data:
            tmp.append(vars(element))
        return tmp

    def graph_max_drones(self) -> dict[str, int]:
        """Return the maximum number of drones that each hub can hold.

        The end hub can hold all the drones.

        Returns:
            A dict that maps each hub name to its capacity.
        """
        lst: list[tuple[str, Any]] = []
        start_hub = self.start_hub
        end_hub = self.end_hub
        hub = self.hub
        tmp1 = start_hub["name"]
        tmp2 = start_hub["metadata"]
        tmp = tmp2.split()
        for el in tmp:
            res = el.split("=")
            if res[0] == "max_drones":
                lst.append((tmp1, res[1]))
        tmp1 = end_hub["name"]
        tmp2 = end_hub["metadata"]
        tmp = tmp2.split()
        for el in tmp:
            res = el.split("=")
            if res[0] == "max_drones":
                lst.append((tmp1, self.nb_drones.get("nb_drones", 0)))
        for element in hub:
            tmp1 = element["name"]
            tmp2 = element["metadata"]
            tmp = tmp2.split()
            for el in tmp:
                res = el.split("=")
                if res[0] == "max_drones":
                    lst.append((tmp1, res[1]))
                    break
        dictionnary: dict[str, int] = {}
        for content in lst:
            a, b = content
            dictionnary[a] = (int(b))
        return dictionnary

    def graph_max_link(self) -> dict[str, int]:
        """Return the maximum number of drones on each connection.

        Returns:
            A dict that maps "name1-name2" to its capacity.
        """
        tmp = self.connection
        dictionnary: dict[str, int] = {}
        for element in tmp:
            tmp1 = element["name1"]
            tmp2 = element["name2"]
            tmp3 = element["metadata"]
            result = tmp3.lstrip("[").rstrip("]")
            res = result.split("=")
            if res[0] == "max_link_capacity":
                dictionnary[f"{tmp1}-{tmp2}"] = (int(res[1]))
        return dictionnary

    def cord_connection(
            self, data: list[dict[str, str]]) -> list[tuple[str, str]]:
        """Return the pair of hub names of each connection.

        Args:
            data: List of connections as dicts.

        Returns:
            A list of (name1, name2).
        """
        lst: list[tuple[str, str]] = []
        for element in data:
            lst.append((element["name1"], element["name2"]))
        return lst

    def pathfinder(self, lst_conction: list[tuple[str, str]],
                   data_start: str) -> list[str]:
        """Return the hubs that can be reached from a hub.

        Args:
            lst_conction: List of (name1, name2).
            data_start: Name of the hub to leave.

        Returns:
            The names of the hubs linked from data_start.
        """
        lst: list[str] = []
        for element in lst_conction:
            starts, end = element
            if starts == data_start:
                lst.append(end)
        return lst

    def get_meta(self, data: str) -> float:
        """Return the cost of a hub from its zone.

        Args:
            data: Metadata of the hub, for example "zone=restricted".

        Returns:
            2.0 for a restricted zone, 0.0 for a blocked zone and 1.0
            for the others.
        """
        tmp = data.split()
        after_trudata: list[str] = []
        for el in tmp:
            t = el.split("=")
            if t[0] == "zone":
                after_trudata.append(t[1])
        if after_trudata[0] == "restricted":
            return float(2)
        elif after_trudata[0] == "blocked":
            return float(0)
        else:
            return float(1)

    def set_data_in_graph(self) -> list[tuple[str, float]]:
        """Return the cost of the start hub, the end hub and the hubs.

        Returns:
            A list of (hub name, cost).

        Raises:
            Exception: If the start hub or the end hub is blocked.
        """
        lst: list[tuple[str, float]] = []
        hub = self.hub
        start = self.start_hub
        end = self.end_hub
        data_start = (start["name"], self.get_meta(start["metadata"]))
        data_end = (end["name"], self.get_meta(end["metadata"]))
        _, weight = data_start
        _, w = data_end
        if weight == 0.0:
            raise Exception("startHub blocked")
        elif w == 0.0:
            raise Exception("endHub blocked")
        else:
            lst.append(data_start)
            lst.append(data_end)
            for element in hub:
                hub_name = element["name"]
                zone = self.get_meta(element["metadata"])
                lst.append((hub_name, zone))
            return lst

    def get_weight(self, weight: str,
                   tmp_weight: list[tuple[str, float]]) -> float:
        """Return the cost of a hub.

        Args:
            weight: Name of the hub.
            tmp_weight: List of (hub name, cost).

        Returns:
            The cost of the hub.

        Raises:
            KeyError: If the hub is not in tmp_weight.
        """
        for x, y in tmp_weight:
            if x == weight:
                return y
        raise KeyError(weight)

    def set_graph(self) -> dict[str, dict[str, float]]:
        """Build the weighted graph of the map.

        Returns:
            A dict that maps each hub name to the cost of reaching each
            of its neighbours.
        """
        connection = self.connection
        start = self.start_hub
        data_starts = start["name"]
        lst_conection = self.cord_connection(connection)
        tmp_data_hub = self.set_data_in_graph()
        lst_tmp: list[str] = []
        lst_tmp.append(data_starts)
        for a, b in lst_conection:
            if a not in lst_tmp:
                lst_tmp.append(a)
            if b not in lst_tmp:
                lst_tmp.append(b)
        graph: dict[str, dict[str, float]] = {}
        for element in lst_tmp:
            weight = self.get_weight(element, tmp_data_hub)
            path = self.pathfinder(lst_conection, element)
            if path and weight > 0:
                d: dict[str, float] = {}
                for el in path:
                    d.update({el: self.get_weight(el, tmp_data_hub) + weight})
                graph.update({element: d})
            else:
                graph[element] = {}
        return graph


class Algo:
    """Search the paths of the drones in the graph."""

    def dijkstra(self, graph: dict[str, dict[str, float]],
                 start: str, data: GetData) -> dict[str, list[str]]:
        """Find, for each hub, the hubs that lead to it with the least cost.

        A hub or a link whose capacity is 0 is never used.

        Args:
            graph: Weighted graph, hub name -> {neighbour: cost}.
            start: Name of the start hub.
            data: Data of the map, used to read the capacities.

        Returns:
            A dict that maps each hub to the list of its predecessors on
            the shortest paths.
        """
        dictionnary = {k: float("inf") for k in graph}
        dictionnary[start] = 0
        lst_not_visited = [k for k in graph]
        path: dict[str, list[str]] = {k: [] for k in lst_not_visited}
        gmd = Graph(data).graph_max_drones()
        gml = Graph(data).graph_max_link()
        while lst_not_visited:
            sommet: Optional[str] = None
            d_min = float("inf")
            for element in lst_not_visited:
                if dictionnary[element] < d_min:
                    d_min = dictionnary[element]
                    sommet = element
            if sommet is None:
                break
            lst_not_visited.remove(sommet)
            for vs, weight in graph[sommet].items():
                d = dictionnary[sommet] + weight
                if (d < dictionnary[vs] and gmd[vs] != 0
                        and gml[f"{sommet}-{vs}"] != 0):
                    dictionnary[vs] = d
                    path[vs] = [sommet]
                if (dictionnary[vs] == d and dictionnary[vs] != float("inf")
                        and gmd[vs] != 0 and gml[f"{sommet}-{vs}"] != 0):
                    if sommet not in path[vs]:
                        path[vs].append(sommet)
        return path

    def verified_weight(self, data: str, map: Graph) -> bool:
        """Tell if a hub has a zone that is not normal, restricted or blocked.

        Args:
            data: Name of the hub.
            map: Graph that contains the hubs.

        Returns:
            False for a normal, restricted or blocked zone, True for the
            others (priority).
        """
        d: dict[str, str] = {}
        d[map.start_hub["name"]] = map.start_hub["metadata"]
        d[map.end_hub["name"]] = map.end_hub["metadata"]
        for e in map.hub:
            d[e["name"]] = e["metadata"]
        tmp = d[data].split()
        after_trudata: list[str] = []
        for el in tmp:
            t = el.split("=")
            if t[0] == "zone":
                after_trudata.append(t[1])
        if after_trudata[0] == "restricted":
            return False
        elif after_trudata[0] == "blocked":
            return False
        elif after_trudata[0] == "normal":
            return False
        else:
            return True

    def ordre_path(self, ph: list[list[str]],
                   map: Graph) -> list[list[str]]:
        """Sort the paths to put first those with a priority hub.

        Args:
            ph: List of paths, a path is a list of hub names.
            map: Graph that contains the hubs.

        Returns:
            The same paths, sorted.
        """
        lst: list[tuple[str, int]] = []
        path: list[list[str]] = []
        count = 0
        if len(ph) == 1:
            return ph
        intersection = ph[0][0]
        for elements in zip(*ph):
            if len(set(elements)) > 1:
                if (intersection, count - 1) not in lst:
                    lst.append((intersection, count - 1))
                continue
            intersection = elements[0]
            count += 1

        for i in lst:
            _, pos = i
            for row in ph:
                temp = row[pos + 1]
                if self.verified_weight(temp, map):
                    path.append(row)

        for ls in ph:
            if ls not in path:
                path.append(ls)
        return path

    def path(self, path: dict[str, list[str]],
             map: Graph) -> list[list[str]]:
        """Build every shortest path from the start hub to the end hub.

        Args:
            path: Predecessors of each hub, given by dijkstra.
            map: Graph that contains the start hub and the end hub.

        Returns:
            The list of paths, each path is a list of hub names.

        Raises:
            Exception: If there is no path to the end hub.
        """
        start = map.start_hub["name"]
        end = map.end_hub["name"]
        if end in path:
            if not path[end]:
                raise Exception("not path until end_hub")
        else:
            raise Exception("not path until end_hub")
        result: list[list[str]] = []
        pile = [[end]]
        while pile:
            tmp = pile.pop()
            noeud = tmp[0]
            if noeud == start:
                result.append((tmp))
                continue
            for p in path[noeud]:
                pile.append([p] + tmp)
        pth = self.ordre_path(result, map)
        return pth

    def loading(self, info: Graph, getdata: GetData) -> list[list[str]]:
        """Build the weighted graph and find the paths of the drones.

        The error is printed and the program exits if the graph is
        invalid or if there is no path.

        Args:
            info: Graph of the map.
            getdata: Data of the map, used to read the capacities.

        Returns:
            The list of paths, each path is a list of hub names.
        """
        try:
            Graph1 = info.set_graph()
            start = info.start_hub["name"]
            path = self.dijkstra(Graph1, start, getdata)
            truepath = self.path(path, info)
            if not truepath:
                raise Exception("not path")
            return truepath
        except Exception as e:
            print(e)
            sys.exit(0)
