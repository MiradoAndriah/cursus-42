"""Parsing and validation of the drone map file."""

import sys

Entry = tuple[str, int]
Data = dict[str, list[Entry]]


class ParsingError(Exception):
    """Raised when the map file is invalid."""


class ParsingProject:
    """Read, clean and validate the map file of the simulation."""

    def read_file(self, files: str) -> list[tuple[int, str]]:
        """Read a file and number its lines from 1.

        The program exits if the file cannot be read.

        Args:
            files: Path of the file to read.

        Returns:
            A list of (line number, line).
        """
        try:
            with open(files, "r") as file:
                content = file.read().splitlines()
            result: list[tuple[int, str]] = []
            for line, valu in enumerate(content, 1):
                result.append((line, valu))
            return result
        except (FileNotFoundError, Exception) as e:
            print(f"file incorect: {e}")
            sys.exit(0)

    def remove_space(
        self, list_withspace: list[tuple[int, str]]
    ) -> list[tuple[int, str]]:
        """Remove the empty lines.

        Args:
            list_withspace: List of (line number, line).

        Returns:
            The lines that are not empty.
        """
        return [(nbr, line) for nbr, line in list_withspace if line != ""]

    def remove_comment(
            self, lst: list[tuple[int, str]]
            ) -> list[tuple[int, str]]:
        """Remove the lines that start with '#'.

        Args:
            lst: List of (line number, line).

        Returns:
            The lines that are not comments.
        """
        return [(nbr, line) for nbr, line in lst if not line.startswith("#")]

    def remove_comment_after(
            self, lst: list[tuple[int, str]]
            ) -> list[tuple[int, str]]:
        """Remove the comment placed after a value on a line.

        Args:
            lst: List of (line number, line).

        Returns:
            The same list, each line cut before the first '#'.
        """
        split_line: list[tuple[int, str]] = []
        for nbr, line in lst:
            lines = []
            lines = line.split("#")
            if len(lines) >= 2:
                split_line.append((nbr, lines[0]))
            else:
                split_line.append((nbr, line))
        return split_line

    def convert_tuples(
            self, data: list[tuple[int, str]]
            ) -> list[tuple[int, str, str]]:
        """Split each line on ':' into a key and a value.

        The program exits if a line has no valid format or if nb_drones
        is not the first line.

        Args:
            data: List of (line number, line).

        Returns:
            A list of (line number, key, stripped value).
        """
        list_data: list[tuple[int, str, str]] = []
        lst: list[tuple[int, str, str]] = []
        try:
            for nbr, valu in data:
                list_line = valu.split(":")
                if len(list_line) != 2:
                    raise ParsingError(f"line:{nbr} error, invalid format")
                else:
                    x, y = list_line
                    list_data.append((nbr, x, y.rstrip(" ")))
                    lst.append((nbr, x, y.strip()))
            self.check_format_before_process(list_data)
            nbr, b, _ = list_data[0]
            if b != "nb_drones":
                raise ParsingError(f"line:{nbr} add nb_drones in first lines")
            return lst
        except (Exception, ParsingError) as e:
            print(e)
            sys.exit(0)

    def check_name_definied_in_connection(
        self, data: list[tuple[int, str, str]]
    ) -> None:
        """Check that a connection only uses hubs defined before it.

        Args:
            data: List of (line number, key, value), in the order of
                the file.

        Raises:
            ParsingError: If a connection uses a name that is not
                defined above it in the file.
        """
        lst: list[str] = []
        for element in data:
            nbr, key, valu = element
            if not valu:
                raise ParsingError(f"line:{nbr}, not data the value '{key}'")
            tmp = valu.split()
            if key != "connection" or key != "nb_drones":
                lst.append(tmp[0])
            if key == "connection":
                tmp1 = tmp[0].split("-")
                if len(tmp1) != 2:
                    raise ParsingError(
                        f"line:{nbr}, format " "name in connection invalid"
                    )
                if tmp1[0] not in lst:
                    raise ParsingError(
                        f"line:{nbr}, name "
                        f"'{tmp1[0]}' not defined in connection"
                    )
                if tmp1[1] not in lst:
                    raise ParsingError(
                        f"line:{nbr}, name "
                        f"'{tmp1[1]}' not defined in connection"
                    )

    def change_dict(self, content: list[tuple[int, str, str]]) -> Data:
        """Group the (line, key, value) tuples by key.

        Args:
            content: List of (line number, key, value).

        Returns:
            A dict that maps each key to its list of (value, line number).

        Raises:
            ParsingError: If nb_drones, start_hub or end_hub is
                duplicated.
        """
        dictionary: Data = {}
        lst = ["nb_drones", "start_hub", "end_hub"]
        for element in content:
            nbr, key, value = element
            if key == lst[0] or key == lst[1] or key == lst[2]:
                if key in dictionary:
                    raise ParsingError(
                        f"line:{nbr} avoid duplication of '{key}'"
                        )
            if key not in dictionary:
                dictionary[key] = []
            dictionary[key].append((value, nbr))
        return dictionary

    def check_path_connection(self, data: Data) -> None:
        """Check that the hubs and the connections are valid.

        Args:
            data: Parsed file, each key maps to a list of
                (value, line number).

        Raises:
            ParsingError: If a hub name is duplicated, if a connection
                is duplicated or reversed, or if it uses a hub that
                does not exist.
        """
        receive: list[str] = []
        for content in data:
            if content in ("hub", "start_hub", "end_hub"):
                for item in data[content]:
                    data_0, _ = item
                    res1 = data_0.split()
                    receive.append(res1[0])
        for element in data:
            if element == "hub":
                tmp: list[tuple[str, int]] = []
                for data1, nb_line in data[element]:
                    _res = data1.split()
                    tmp.append((_res[0], nb_line))
                temp: list[str] = []
                for dt, nbr_l in tmp:
                    if dt in temp:
                        raise ParsingError(
                            f"lines{nbr_l}, avoid duplicate"
                            f" the name '{dt}'"
                        )
                    temp.append(dt)

            if element == "connection":
                result = data[element]
                res: list[Entry] = []
                for el, nb in result:
                    res.append((el, nb))
                check: list[str] = []
                for k, v in res:
                    if k in check:
                        raise ParsingError(
                            f"lines: {v}, invalid : there is a "
                            f"duplication in '{element}'"
                        )
                    check.append(k)
                tmp1: list[tuple[str, str]] = []
                tmp2: list[tuple[str, str, int]] = []
                tmp3: list[tuple[str, int]] = []
                for k, line in result:
                    parts = k.split(" ")
                    after_content = parts[0]
                    next_content = after_content.split("-")
                    tmp1.append((next_content[0], next_content[1]))
                    tmp2.append((next_content[1], next_content[0], line))
                    tmp3.append((next_content[0], line))
                    tmp3.append((next_content[1], line))
                count = 0
                for e in range(len(tmp2)):
                    name, direction, lines = tmp2[e]
                    if (name, direction) in tmp1:
                        for pair in tmp1:
                            if pair == (name, direction):
                                raise ParsingError(
                                    f"line:{lines + count}, "
                                    f"Error '{name}-{direction}'"
                                )
                            count += 1
        for element, ln in tmp3:
            if element not in receive:
                raise ParsingError(f"lines:{ln}, data invalid '{element}'")

    def valid_cordinate(self, data: Data) -> None:
        """Check that two hubs do not have the same coordinates.

        Args:
            data: Parsed file, each key maps to a list of
                (value, line number).

        Raises:
            ParsingError: If two hubs have the same x and y.
        """
        lst: list[tuple[str, str, int]] = []
        for element in data:
            if element == "start_hub" or element == "end_hub" \
                    or element == "hub":
                for el, nbr in data[element]:
                    tmp = el.split()
                    lst.append((tmp[1], tmp[2], nbr))
        temp: list[tuple[str, str]] = []
        for x, y, nbrline in lst:
            if (x, y) in temp:
                raise ParsingError(f"line:{nbrline}, overlap of cordinate")
            else:
                temp.append((x, y))

    def valid_data(self, data: Data) -> None:
        """Validate the keys, the coordinates and the zones of the file.

        The program exits as soon as an error is found.

        Args:
            data: Parsed file, each key maps to a list of
                (value, line number).
        """
        interrupt = False
        data_check = ["nb_drones", "start_hub", "end_hub"]
        data_check_0: list[str] = []
        for keys in data:
            data_check_0.append(keys)
        try:
            for key in data_check:
                if key not in data:
                    raise ParsingError(f"EMPTY DATA add {key} for complete")
            for key in data_check_0:
                if key == "nb_drones":
                    res = data["nb_drones"]
                    result, nbr = res[0]
                    try:
                        valu = int(result)
                        if valu < 0:
                            interrupt = True
                            raise ParsingError(
                                f"line:{nbr} change the value "
                                f"'{key}' " "to positive"
                            )
                        elif valu == 0:
                            interrupt = True
                            raise ParsingError(
                                f"line:{nbr} change the value '{key}', "
                                "without drones simule"
                            )
                    except (Exception, ParsingError) as e:
                        if not interrupt:
                            print(
                                f"line:{nbr}, invalid convert data to int "
                                "'nb_drone'"
                            )
                        else:
                            print(e)
                        sys.exit(0)
                elif key in ("end_hub", "start_hub", "hub", "connection"):
                    from parsing_valid_format import Hub, Connection

                    if key == "end_hub":
                        if Hub().check_forma_hub(data["end_hub"], key):
                            Hub().valid_hub(data["end_hub"], key)
                    elif key == "hub":
                        if Hub().check_forma_hub(data["hub"], key):
                            Hub().valid_hub(data["hub"], key)
                    elif key == "connection":
                        Connection().check_format_connection(
                            data["connection"], key
                            )
                    else:
                        if Hub().check_forma_hub(data["start_hub"], key):
                            Hub().valid_hub(data["start_hub"], key)
        except (ParsingError, Exception) as e:
            print(e)
            sys.exit(0)

    def check_format_before_process(
            self, data: list[tuple[int, str, str]]
            ) -> None:
        """Check the spaces and the dashes of each line.

        Args:
            data: List of (line number, key, value) split on ':'.

        Raises:
            ParsingError: If a space or a dash is misplaced in a key or
                in a value, or if a hub name contains a dash.
        """
        caracteres_speciaux = [" ", "-"]
        res_0: list[tuple[int, str]] = []
        res_1: list[tuple[int, str]] = []
        j = 0
        for el in data:
            nbr, cle, valu = el
            res_0.append((nbr, cle))
            res_1.append((nbr, valu))

            if cle == "nb_drones":
                if not valu:
                    raise ParsingError(f"line:{nbr}, not data in {cle}")

            if cle == "start_hub" or cle == "hub" or cle == "end_hub":
                tmp = valu.lstrip(" ").split()
                if not tmp:
                    raise ParsingError(f"line:{nbr}, not data in {cle}")
                if "-" in tmp[0]:
                    raise ParsingError(
                        f"line:{nbr}, incorect don't use "
                        f"dashes in name '{tmp[0]}'"
                    )

        for nb, element in res_0:
            keep = any(k in caracteres_speciaux for k in element)
            if keep:
                raise ParsingError(f"line:{nb}, incorrect key '{element}'")
        nbrs, content = res_1[0]
        if content[0] != " ":
            _, v = res_0[j]
            raise ParsingError(f"line:{nbrs}, missing space after ':' '{v}'")
        if content[0] == " " and content[1] == " ":
            _, v = res_0[j]
            raise ParsingError(f"line:{nbrs}, incorrect space in '{v}'")
        for n, element in res_1:
            for i in range(len(element) - 1):
                if element[0] != " ":
                    _, v1 = res_0[j]
                    raise ParsingError(
                        f"line:{n}, missing space after ':' '{v1}'"
                        )
                if element[i] == " " and element[i + 1] == " ":
                    _, v2 = res_0[j]
                    raise ParsingError(f"line:{n}, incorrect space in '{v2}'")
                if element[i] == "-" and element[i + 1] == "-":
                    _, v3 = res_0[j]
                    raise ParsingError(
                        f"line:{n}, incorrect  dashes in '{v3}'"
                        )
            j += 1

    def parse_file(self, file_name: str) -> Data:
        """Read, clean and validate the map file.

        The program exits if the file is invalid.

        Args:
            file_name: Path of the map file, the last command line
                argument by default.

        Returns:
            A dict that maps each key to its list of (value, line number).
        """
        try:
            content_file = self.read_file(file_name)
            no_space_content = self.remove_space(content_file)
            no_comment_before = self.remove_comment(no_space_content)
            if not no_comment_before:
                raise ParsingError("missing data")
            no_comment_after = self.remove_comment_after(no_comment_before)
            tuples = self.convert_tuples(no_comment_after)
            self.check_name_definied_in_connection(tuples)
            change_to_dict = self.change_dict(tuples)
            self.valid_data(change_to_dict)
            self.valid_cordinate(change_to_dict)
            self.check_path_connection(change_to_dict)
            return change_to_dict
        except (ParsingError, FileNotFoundError) as e:
            print(e)
            sys.exit(0)
