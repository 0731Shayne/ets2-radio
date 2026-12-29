"""Windows desktop app for ETS2 Radio. Run from source or a PyInstaller folder."""
import asyncio
import os
from pathlib import Path
import queue
import shutil
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

import radio

TITLE = "欧卡电台"
SHORTCUT = "ETS2 Radio (0731Shayne).lnk"


def startup_link():
    return radio.win_folder(7) / SHORTCUT


def set_login(enable, link, executable):
    """Use a visible, user-owned shortcut. Never write to the registry or all-users Startup."""
    if link.name != SHORTCUT or link.is_symlink():
        raise ValueError("快捷方式路径无效。")
    # Arguments are passed as data so shell metacharacters in paths are harmless.
    env = dict(os.environ, RADIO_LINK=str(link), RADIO_EXE=str(executable),
               RADIO_MODE="on" if enable else "off")
    command = r"""
$ErrorActionPreference = 'Stop'
$tag = 'ETS2 Radio - start minimized (0731Shayne)'
$shell = New-Object -ComObject WScript.Shell
$link = $shell.CreateShortcut($env:RADIO_LINK)
$exists = Test-Path -LiteralPath $env:RADIO_LINK
if ($exists -and $link.Description -ne $tag) { throw 'Shortcut name in use' }
if ($env:RADIO_MODE -eq 'on') {
    $link.TargetPath = $env:RADIO_EXE
    $link.WorkingDirectory = Split-Path -LiteralPath $env:RADIO_EXE
    $link.Arguments = '--autostart'
    $link.Description = $tag
    $link.Save()
} elseif ($exists) {
    Remove-Item -LiteralPath $env:RADIO_LINK
}
"""
    exe = radio.SYSTEM / "WindowsPowerShell/v1.0/powershell.exe"
    subprocess.run([str(exe), "-NoProfile", "-NonInteractive", "-Command", command],
                   env=env, timeout=15, capture_output=True, check=True, **radio.PROC)
    if link.exists() != enable:
        raise OSError("登录启动设置未生效。")


class App:
    def __init__(self, root, autostart=False):
        self.root = root
        self.events = queue.SimpleQueue()
        self.stop = threading.Event()
        self.worker = None
        self.exiting = False
        self.installing = None
        self.autostart = autostart
        root.title(TITLE + "  ·  ETS2 Radio")
        root.configure(bg="#eff4f7")
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Microsoft YaHei UI", 10))
        style.configure("TButton", padding=(10, 7), borderwidth=0,
                        background="#e2ebf2", foreground="#163753")
        style.map("TButton", background=[("active", "#ccdeeb")])
        style.configure("Play.TButton", background="#086459", foreground="white")
        style.map("Play.TButton", background=[("active", "#064f48"), ("disabled", "#74908e")])
        style.configure("TCheckbutton", background="white")
        style.map("TCheckbutton", background=[("active", "white")])
        top = tk.Frame(root, bg="#14384c", padx=24, pady=18)
        top.pack(fill="x")
        self.text(top, "欧卡电台", 18, "#ffffff", True).pack(side="left")
        self.text(top, "38 个频道    ·    Windows", 10, "#a9e8dd").pack(side="right")
        panel = tk.Frame(root, bg="white", padx=20, pady=18)
        panel.pack(fill="x", padx=16, pady=(16, 0))
        self.text(panel, "游戏电台清单", 11, bold=True).pack(anchor="w")
        try:
            initial = radio.win_folder(5) / "Euro Truck Simulator 2/live_streams.sii"
        except OSError:
            initial = ""
        row = tk.Frame(panel, bg="white")
        row.pack(fill="x", pady=(8, 10))
        self.path = tk.StringVar(value=str(initial))
        entry = ttk.Entry(row, textvariable=self.path, width=55, state="readonly")
        entry.pack(side="left", fill="x", expand=True, ipady=5, padx=(0, 8))
        entry.xview_moveto(1)
        ttk.Button(row, text="选择文件", command=self.browse).pack(side="right")
        actions = tk.Frame(panel, bg="white")
        actions.pack(fill="x")
        ttk.Button(actions, text="安装 / 更新频道", command=self.install).pack(side="left")
        ttk.Button(actions, text="恢复备份", command=lambda: self.install(True)).pack(side="left", padx=8)
        self.text(panel, "首次安装前请退出游戏。保留现有电台和收藏。", 9, "#526373").pack(anchor="w", pady=(9, 0))
        player = tk.Frame(root, bg="white", padx=20, pady=16)
        player.pack(fill="x", padx=16, pady=16)
        self.status = self.text(player, "准备就绪", 11, bold=True)
        self.status.configure(wraplength=480, justify="left")
        self.status.pack(anchor="w")
        row = tk.Frame(player, bg="white")
        row.pack(fill="x", pady=(12, 10))
        self.play = ttk.Button(row, text="启动电台", command=self.toggle, style="Play.TButton")
        self.play.pack(side="left")
        self.ff = ttk.Button(row, text="安装 FFmpeg", command=self.install_encoder)
        self.ff.pack(side="left", padx=8)
        ttk.Button(row, text="最小化", command=root.iconify).pack(side="right")
        self.login = tk.BooleanVar(value=startup_link().exists())
        self.check = ttk.Checkbutton(player, text="随 Windows 登录启动电台并最小化", variable=self.login,
                                     command=self.change_login)
        self.check.pack(anchor="w")
        if not getattr(sys, "frozen", False):
            self.check.configure(state="disabled")
        self.text(player, "只在选台后联网转码。关闭窗口会停止服务。", 9, "#526373").pack(anchor="w", pady=(8, 0))
        self.refresh()
        root.after(150, self.poll)
        if autostart:
            root.after(250, self.toggle)

    @staticmethod
    def text(parent, text, size, color="#14384c", bold=False):
        return tk.Label(parent, text=text, fg=color, bg=parent.cget("bg"),
                        font=("Microsoft YaHei UI", size, "bold" if bold else "normal"))

    def refresh(self):
        radio.FF[0] = radio.find_ffmpeg()
        self.encoder = bool(shutil.which(radio.FF[0]))
        self.ff.configure(state="disabled" if self.encoder else "normal")
        if not self.encoder:
            self.status.configure(text="请先安装 FFmpeg，或把 ffmpeg.exe 放在应用旁。")
        else:
            self.status.configure(text="尚未启动  ·  首次使用请先安装频道")

    def install_encoder(self):
        if self.installing is not None or self.worker:
            return
        if not messagebox.askyesno(TITLE, "通过 Windows 程序包管理器安装 Gyan.FFmpeg 到当前用户？\n"
                                   "将打开 WinGet 窗口，需联网。也可自行提供 ffmpeg.exe。"):
            return
        try:
            winget = Path(os.environ["LOCALAPPDATA"]) / "Microsoft/WindowsApps/winget.exe"
            if not winget.is_file():
                raise OSError("未找到 WinGet。请手动安装 FFmpeg。")
            self.installing = subprocess.Popen([str(winget), "install", "--exact", "--id",
                                               "Gyan.FFmpeg", "--source", "winget", "--scope", "user"],
                                              creationflags=subprocess.CREATE_NEW_CONSOLE)
            self.ff.configure(state="disabled")
            self.play.configure(state="disabled")
            self.status.configure(text="请在 WinGet 窗口中完成安装。")
        except OSError as exc:
            messagebox.showerror(TITLE, str(exc))

    def browse(self):
        name = filedialog.askopenfilename(title="选择欧卡 2 电台清单", filetypes=[("电台清单", "live_streams.sii")])
        if name:
            self.path.set(name)

    def change_login(self):
        try:
            set_login(self.login.get(), startup_link(), Path(sys.executable))
        except (ValueError, OSError, subprocess.SubprocessError):
            self.login.set(startup_link().exists())
            messagebox.showerror(TITLE, "未能修改当前用户的启动快捷方式，请检查启动文件夹权限。")

    def install(self, restore=False):
        if self.worker:
            messagebox.showinfo(TITLE, "请先停止电台，并正常退出游戏。")
            return
        try:
            if not self.path.get():
                raise ValueError("请先选择 live_streams.sii。")
            file = radio.game_file(self.path.get())
            if restore:
                if not messagebox.askyesno(TITLE, "将电台清单恢复至上次安装前？"):
                    return
            else:
                self.refresh()
                if not self.encoder:
                    raise ValueError("请先安装 FFmpeg。")
                radio.quiet_block()
            radio.update(file, restore, log=lambda text: messagebox.showinfo(TITLE, text))
            if not restore:
                self.toggle()
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
            messagebox.showerror(TITLE, str(exc))

    def toggle(self):
        if self.worker:
            self.stop.set()
            self.play.configure(state="disabled")
            return
        self.refresh()
        if not self.encoder:
            return
        self.stop.clear()
        self.status.configure(text="正在启动…")
        self.play.configure(text="停止电台")
        self.worker = threading.Thread(target=self.run)
        self.worker.start()

    def run(self):
        radio.report = lambda text: self.events.put(("status", text))
        try:
            asyncio.run(radio.main(closing=self.stop, ready=lambda: self.events.put(("ready", ""))))
        except Exception as exc:
            self.events.put(("error", "无法启动，请检查 FFmpeg 或是否已打开另一个电台窗口。\n" + str(exc)))
        finally:
            radio.report = None
            self.events.put(("end", ""))

    def poll(self):
        if self.installing and self.installing.poll() is not None:
            self.installing = None
            self.play.configure(state="normal")
            self.refresh()
            if not self.encoder:
                messagebox.showinfo(TITLE, "尚未找到 FFmpeg。如果已经安装，请重新打开应用。")
        while not self.events.empty():
            kind, text = self.events.get()
            if kind == "ready" and self.autostart:
                self.autostart = False
                self.root.iconify()
            if kind == "status":
                self.status.configure(text=text)
            if kind == "error" and not self.exiting:
                messagebox.showerror(TITLE, text)
            if kind == "end":
                self.worker.join()
                self.worker = None
                self.play.configure(state="normal", text="启动电台")
                self.status.configure(text="电台已停止")
        if self.exiting and not self.worker:
            self.root.destroy()
        else:
            self.root.after(150, self.poll)

    def close(self):
        self.exiting = True
        self.stop.set()
        self.play.configure(state="disabled")
        self.root.withdraw()


if __name__ == "__main__":
    if not radio.WINDOWS:
        raise SystemExit("Windows only")
    import ctypes
    ctypes.windll.user32.SetProcessDPIAware()
    window = tk.Tk()
    App(window, "--autostart" in sys.argv)
    window.mainloop()
