from __future__ import annotations

import csv
from io import StringIO


def crear_csv(
    cabeceras: list[str],
    filas: list[list],
    delimitador: str = ",",
) -> bytes:
    salida = StringIO(newline="")
    escritor = csv.writer(salida, delimiter=delimitador, lineterminator="\r\n")
    escritor.writerow(cabeceras)
    escritor.writerows(filas)
    return salida.getvalue().encode("utf-8-sig")
