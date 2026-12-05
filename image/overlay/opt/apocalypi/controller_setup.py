"""Offline, controller-driven button setup for devices without saved profiles."""
import argparse
import signal
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from controller_input import Capture, CONFIG, DATA, SDL2, STEPS, block_unknown, load_database, read_configs, resolve, save_config


class SetupDialog:
    def __init__(self, root, backend, device, config=CONFIG, integrate=True):
        self.root, self.backend, self.device = root, backend, device
        self.config, self.integrate = config, integrate
        self.capture = Capture(device)
        self.finished = False
        self.saved = False
        self.timer = None
        root.title('Controller button setup')
        root.geometry('640x420')
        root.configure(bg='#132d2e')
        ttk.Label(root, text='Set up ' + device.get_name(), font=('DejaVu Sans', 17), wraplength=580).pack(padx=18, pady=18)
        self.status = ttk.Label(root, font=('DejaVu Sans', 20), anchor='center', justify='center', wraplength=580)
        self.status.pack(fill='both', expand=True, padx=18)
        ttk.Label(root, text='Release each control before the next one.\nUse D-pad or stick for directions; buttons for the other controls.\nXbox A / PlayStation Cross opens; B / Circle goes back.',
                  justify='center', wraplength=580).pack(padx=16, pady=8)
        ttk.Button(root, text='Skip controller (Esc)', command=self.cancel).pack(pady=14)
        root.bind('<Escape>', lambda event: self.cancel())
        root.protocol('WM_DELETE_WINDOW', self.cancel)
        self.refresh()
        self.timer = root.after(50, self.tick)

    def refresh(self):
        if self.capture.index < len(STEPS):
            self.status.configure(text=f'{self.capture.index + 1} / {len(STEPS)}\nPress {STEPS[self.capture.index][1]}')

    def tick(self):
        self.timer = None
        active = self.backend.devices()
        if self.device.get_instance_id() not in active:
            self.status.configure(text='Controller disconnected.\nReconnect it and reopen setup.')
            return
        if self.capture.feed(self.device):
            if self.capture.index == len(STEPS):
                self.status.configure(text='Saving controller setup…')
                self.root.update_idletasks()
                try:
                    save_config(self.capture.entry, self.config, integrate=self.integrate)
                    self.saved = True
                    self.cancel()
                    return
                except Exception as error:
                    self.status.configure(text='Setup could not finish:\n' + str(error))
                    return
            self.refresh()
        if not self.finished:
            self.timer = self.root.after(50, self.tick)

    def cancel(self):
        if self.finished:
            return
        self.finished = True
        if self.timer:
            self.root.after_cancel(self.timer)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--guid', help='Prompt only this device')
    parser.add_argument('--unknown', action='store_true', help='Prompt unknown connected devices before ES starts')
    args = parser.parse_args()
    database = load_database()
    backend = SDL2(DATA / 'gamecontrollerdb-usb.txt')
    def stop(signum, frame):
        raise SystemExit(0)
    signal.signal(signal.SIGTERM, stop)
    try:
        devices = list(backend.devices().values())
        for device in devices:
            if args.guid and device.get_guid() != args.guid:
                continue
            entry, source = resolve(device, read_configs(), database)
            if entry is not None:
                continue
            root = tk.Tk()
            dialog = SetupDialog(root, backend, device)
            root.mainloop()
            if not dialog.saved:
                block_unknown(dialog.capture.entry)
    finally:
        backend.close()


if __name__ == '__main__':
    main()
