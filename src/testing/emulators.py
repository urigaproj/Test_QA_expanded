"""
Functions that start the ammeter emulators. The config file refers to them by name.
To add a new type of emulator, write its class in `Ammeters/` and a function for it here.
"""
from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter


def run_greenlee_emulator(port: int) -> None:
    greenlee = GreenleeAmmeter(port)
    greenlee.start_server()


def run_entes_emulator(port: int) -> None:
    entes = EntesAmmeter(port)
    entes.start_server()


def run_circutor_emulator(port: int) -> None:
    circutor = CircutorAmmeter(port)
    circutor.start_server()
