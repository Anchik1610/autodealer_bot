"""Игра в терминале без Telegram. Демосохранение хранится отдельно."""
from pathlib import Path
from autodealer.game import Dealer


def main():
    dealer = Dealer(Path(__file__).with_name("demo.sqlite"))
    command = "home"
    while True:
        text, rows = dealer.handle("demo", command)
        options = [entry for row in rows for entry in row]
        print("\n", text, "\n", sep="")
        for number, (caption, _) in enumerate(options, 1):
            print(f"{number}. {caption}")
        while True:
            choice = input("\nНомер действия (0 — выход): ").strip()
            if choice == "0":
                return
            if choice.isdecimal() and len(choice) < 3 and 1 <= int(choice) <= len(options):
                command = options[int(choice) - 1][1]
                break
            print("Введи номер из списка.")


if __name__ == "__main__":
    main()
