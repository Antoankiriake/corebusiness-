import sys


def main() -> None:
    if "--cli" in sys.argv:
        import cli
        cli.run()
    else:
        import tkinter as tk
        from gui import App
        root = tk.Tk()
        App(root)
        root.mainloop()


if __name__ == "__main__":
    main()
