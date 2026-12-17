"""Validate the format of hubs, connections and their metadata."""

import sys
from parsing import ParsingError


class Hub:
    """Validate the format of the hubs and of their metadata."""

    def check_bracket(self, data: str, key: str, line: int) -> None:
        """Check that the metadata is correctly enclosed in brackets.

        Args:
            data: Metadata text, for example "[color=red zone=normal]".
            key: Name of the key being checked, used in the messages.
            line: Line number in the file, used in the messages.

        Raises:
            ParsingError: If a bracket is missing, misplaced or not
                closed.
        """
        keep = False
        count_1 = 0
        count = 0
        for element in data:
            if element == "[" and count_1 == 0:
                for content in data:
                    count += 1
                    if content == "]" and count == len(data):
                        keep = True
                    elif content == "]" and count != len(data):
                        raise ParsingError(
                            f"line:{line} invalid format in metadata: "
                            f"missing bracket inside '{key}'")
                    elif content == "[" and count > 1:
                        raise ParsingError(
                            f"line:{line} invalid format in metadata: "
                            f"missing bracket inside '{key}'")
            count_1 += 1
        if not keep:
            raise ParsingError(
                f"line:{line} invalid format in metadata bracket "
                f"not close in '{key}'")

    def valid_hub(self, data: list[tuple[str, int]], hubname: str) -> None:
        """Check the name, the coordinates and the metadata of each hub.

        The program exits if a coordinate is not an integer.

        Args:
            data: List of (hub line, line number).
            hubname: Name of the key being checked, used in the messages.
        """
        interupt = False
        for element, line in data:
            split_data = element.split(" ")
            list_zones = split_data[3::]
            if len(split_data) >= 4:
                interupt = True
            value = {"name": split_data[0], "x": split_data[1],
                     "y": split_data[2]}
            for name, val in value.items():
                try:
                    if name == "name":
                        str(val)
                    else:
                        int(val)
                except Exception:
                    print(f"line:{line}, invalid convert data the "
                          f"coordinate '{name}' in '{hubname}'")
                    sys.exit(0)
            if interupt:
                res = ""
                res = ", ".join(list_zones)
                self.check_bracket(res, hubname, line)
                interupt = False

    def processing(self, metadata: list[str], key: str,
                   line: int) -> tuple[bool, str]:
        """Check the keys and the values of the metadata.

        Args:
            metadata: List of "key=value" strings.
            key: Name of the key being checked ("connection" or a hub).
            line: Line number in the file, used in the messages.

        Returns:
            A tuple (is_valid, message), the message is "ok" when the
            metadata is valid.
        """
        lst = ["zone", "color", "max_drones"]
        lst_1 = ["normal", "blocked", "restricted", "priority"]
        interupt_cle = False
        interupt_zone = False
        if key == "connection":
            if len(metadata) != 1:
                return False, f"line:{line} invalid metadata"
            else:
                parts = metadata[0].split("=")
                if parts[0] == "max_link_capacity":
                    try:
                        valu = int(parts[1])
                        if valu < 0:
                            return False, (
                                f"line:{line} invalid: the value "
                                f"'{parts[0]}' must be positive integer")
                        return True, "ok"
                    except (ParsingError, Exception):
                        return False, (f"line:{line} invalid integer "
                                       f"'{parts[0]}' change to number")
                else:
                    return False, (f"line:{line} invalid '{parts[0]}' "
                                   "change metadata to 'max_link_capacity'")
        for element in metadata:
            res = element.split("=")
            if res[0] in lst:
                interupt_cle = True
            if not interupt_cle:
                return False, (f"line:{line} invalid key '{res[1]}' "
                               "use: zone or color or max_drones")
            if res[0] == "zone":
                if res[1] in lst_1:
                    interupt_zone = True
                if not interupt_zone:
                    return False, (
                        f"line:{line} invalid data '{res[1]}' change: "
                        "normal or blocked or restricted or priority")
                interupt_zone = False
            if res[0] == "color":
                if not all(x.isalpha() or x.isdigit() for x in res[1]):
                    raise ParsingError(f"line:{line} color invalid")
            if res[0] == "max_drones":
                try:
                    valu = int(res[1])
                    if key == "end_hub" or key == "start_hub":
                        continue
                    elif valu < 0:
                        return False, (f"line:{line} invalid: the value "
                                       f"'{res[0]}' must integer positive")
                except (ParsingError, Exception):
                    return False, (f"line:{line} invalid integer "
                                   f"max_drones='{res[1]}'")
            interupt_cle = False
        return True, "ok"

    def check_format(self, data: list[str], key: str, line: int) -> bool:
        """Check the format of the metadata of a hub or a connection.

        Args:
            data: Metadata words, for example ["[color=red", "zone=normal]"].
            key: Name of the key being checked, used in the messages.
            line: Line number in the file, used in the messages.

        Returns:
            True if the format is valid, False if there are more than
            three metadata.

        Raises:
            ParsingError: If a space is misplaced next to a bracket, if a
                metadata is not "key=value", is invalid or is duplicated.
        """
        res: list[str] = []
        new_data: list[str] = []
        for element in data:
            if element == "[":
                raise ParsingError(
                    f"line:{line}, incorect space after bracket")
            if element == "]":
                raise ParsingError(
                    f"line:{line}, incorect space before bracket")
            res.append(element.rstrip("]").lstrip("["))
        res1 = ""
        res1 = " ".join(res)
        after_data = res1.split()
        if len(after_data) > 3:
            return False
        for element in after_data:
            check = element.split("=")
            if len(check) != 2:
                raise ParsingError(f"line:{line}, invalid format to '{key}'")
            new_data.append(check[0])
            new_data.append(check[1])
        valid, message = self.processing(after_data, key, line)
        if not valid:
            raise ParsingError(f"{message} in {key}")
        if len(new_data) != len(set(new_data)):
            raise ParsingError(
                f"line:{line} duplication data in metadata to {key}")
        return True

    def check_forma_hub(self, data: list[tuple[str, int]],
                        key: str) -> bool:
        """Check the format of every hub line that has metadata.

        Args:
            data: List of (hub line, line number).
            key: Name of the key being checked, used in the messages.

        Returns:
            True if at least one hub has metadata, False otherwise.

        Raises:
            ParsingError: If a hub has more than three metadata or if its
                format is invalid.
        """
        interupt = False
        for element, line in data:
            new = element.split(" ")
            new1 = new[3::]
            if len(new) >= 4:
                self.valid_hub([(" ".join(new[:3]), line)], key)
                if not self.check_format(new1, key, line):
                    raise ParsingError(
                        f"line:{line} max 1 <= 'metadata' <= 3 to {key}")
                interupt = True
            else:
                if len(new) < 3:
                    raise ParsingError(f"line:{line}, missing data the value")
                else:
                    self.valid_hub([(" ".join(new[:3]), line)], key)
        if interupt:
            return True
        else:
            return False


class Connection:
    """Validate the format of the connection lines."""

    def check_format_connection(self, data: list[tuple[str, int]],
                                key: str) -> bool:
        """Check that each connection is "name1-name2" with valid metadata.

        Args:
            data: List of (connection line, line number).
            key: Name of the key being checked, used in the messages.

        Returns:
            True if every connection is valid.

        Raises:
            ParsingError: If a connection is not "name1-name2" or if its
                metadata is invalid.
        """
        for element, line in data:
            split_data = element.split()
            res = element.split()
            result = res[0].split("-")
            if len(result) != 2:
                raise ParsingError(f"line:{line} invalid format in {key}")
            if len(split_data) > 1:
                data_check = res[1::]
                Hub().check_format(data_check, key, line)
        return True
