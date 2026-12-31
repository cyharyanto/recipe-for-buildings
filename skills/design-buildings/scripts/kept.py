#!/usr/bin/env python3
"""Runs a program and writes down what its answer stands on, so that it is asked again only when some of that has changed.

  python3 kept.py RECORD.json PROGRAM.py ARGUMENTS...
  python3 kept.py RECORD.json -m MODULE ARGUMENTS...

Nobody has to say what a program reads, because what is said can be wrong. It is watched: every file that it opens or only looks at, every
folder that it lists or imports from, and every setting of the environment that it asks for. Its answer holds as long as all of these are
as they were, and what it made still lies there as it left it. A program that starts another one, talks to a network or a database, or goes
through all settings cannot be followed, and is always asked again.

Not seen: the clock, chance without a fixed seed, and what compiled code does without telling Python. Settings that an installed package goes
through, and not the program itself, are left out. A step that depends on one of these has to be asked with everything.
"""

import atexit
import functools
import hashlib
import io
import json
import os
import runpy
import stat
import sys
import threading
import types

STARTS = "os.exec os.fork os.forkpty os.posix_spawn os.spawn os.startfile os.system pty.spawn subprocess.Popen _winapi.CreateProcess".split()
STARTS += [f"import multiprocessing.popen_{how}" for how in ("fork", "forkserver", "spawn_posix", "spawn_win32")]
NETWORK = "socket.__new__ socket.getaddrinfo socket.gethostbyaddr socket.gethostbyname socket.getnameinfo".split()  # any socket, also one without a connection
BEYOND = {  # what cannot be followed, by the name under which Python tells it
    **dict.fromkeys(STARTS, "it starts another program"),
    **dict.fromkeys(NETWORK, "it talks to a network"),
    **dict.fromkeys(("dbm.open", "sqlite3.connect", "winreg.OpenKey"), "it reads a database"),
}
WRITES = os.O_WRONLY | os.O_RDWR
SYSTEM = ("/proc/", "/sys/", "/dev/")  # what the computer says about itself
STAT, READLINK = os.stat, os.readlink  # as they were before anybody was watched


def _sha(data):
    return hashlib.sha256(data).hexdigest()[:20]


def _content(path):
    try:
        with open(path, "rb") as file:
            return _sha(file.read())
    except OSError:
        return None


def _state(path):
    """What somebody sees who looks at a path without opening it: nothing, a folder, or a file of some size and age; and where it leads"""
    try:
        leads = READLINK(path)
    except (OSError, ValueError):
        leads = None
    try:
        s = STAT(path)
    except (OSError, ValueError):
        return [leads]
    may = stat.S_IMODE(s.st_mode)
    return [leads, may, "folder"] if stat.S_ISDIR(s.st_mode) else [leads, may, s.st_size, s.st_mtime_ns]


def _names(folder, but=()):
    """What lies in a folder, apart from what the program put there itself"""
    try:
        with os.scandir(folder) as there:
            return _sha("\n".join(sorted(f"{e.name} {e.is_dir()}" for e in there if e.name != "__pycache__" and e.name not in but)).encode())
    except OSError:
        return None


def _entries(folder, but=()):
    """The same for somebody who got the size and the age of each file along with its name"""
    try:
        there = sorted(n for n in os.listdir(folder) if n != "__pycache__" and n not in but)
    except OSError:
        return None
    return _sha(json.dumps([[n, _state(os.path.join(folder, n))] for n in there]).encode())


def _setting(value):
    """A setting may be a secret, so its value is never written down"""
    return None if value is None else _sha(os.fsencode(value))


def python():
    """Which Python answers, and with which packages. Their own files are not watched one by one"""
    packages = sorted(n for q in sys.path if q.endswith("-packages") and os.path.isdir(q) for n in os.listdir(q) if n.endswith(".dist-info"))
    return [sys.version, _sha("\n".join(packages).encode())]


def _its_own(path):
    homes = [sys.prefix, sys.base_prefix, sys.exec_prefix, *(q for q in sys.path if q.endswith("-packages"))]
    return path.startswith(SYSTEM) or any(path.startswith(os.path.join(os.path.abspath(h), "")) for h in homes)


def _asker():
    """The file of the program that asks for a setting"""
    frame = sys._getframe(2)
    while frame.f_back and os.path.basename(frame.f_code.co_filename) in ("os.py", "<frozen os>", "<frozen _collections_abc>", "_collections_abc.py"):
        frame = frame.f_back
    return os.path.abspath(frame.f_code.co_filename)


class BuiltIn:
    """Stands for a function that is built into Python. Unlike one that is written in Python, it stays the same when a class holds it"""

    def __init__(self, does):
        self.does = does

    def __call__(self, *what, **how):
        return self.does(*what, **how)


def _telling(look, told):
    """The same function that looks at a path, and tells the watch. The program must not notice any difference"""

    @functools.wraps(look)
    def looked(path, *more, **other):
        told(path)
        return look(path, *more, **other)

    if not isinstance(look, types.BuiltinFunctionType):
        return looked
    instead = functools.update_wrapper(BuiltIn(looked), look)
    for can in (os.supports_dir_fd, os.supports_effective_ids, os.supports_fd, os.supports_follow_symlinks):
        if look in can:
            can.add(instead)
    return instead


class Watch:
    def __init__(self):
        self.looked, self.opened = {}, {}  # {path: what was there when it was looked at first, or opened first}
        self.wrote, self.listed, self.scanned, self.settings, self.beyond = set(), set(), set(), {}, set()
        self.copied = {}  # settings that a package of Python goes through one by one, and which package it is
        self.over = False

    def begin(self):
        for where, names in (
            (os, ("stat", "lstat", "readlink", "access")),
            (os.path, ("exists", "lexists", "isfile", "isdir", "islink", "getsize", "getmtime")),
        ):
            for name in names:
                setattr(where, name, _telling(getattr(where, name), functools.partial(self.note, to=self.look)))
        settings = type(os.environ)
        settings.__getitem__ = self._asking(settings.__getitem__)
        for name in ("__iter__", "__len__", "__repr__"):
            setattr(settings, name, self._going_through(getattr(settings, name)))
        sys.path_importer_cache.clear()  # what Python has listed already is listed again, and heard
        sys.modules.pop("pathlib", None)  # Python 3.10 keeps the functions there that look at a path
        sys.addaudithook(self.hear)

    def _asking(self, ask):
        def asked(environment, key):
            if key in self.copied and self.copied.pop(key) == _asker():
                return ask(environment, key)
            name = os.fsdecode(key) if isinstance(key, (str, bytes)) else repr(key)
            self.settings[name] = None
            value = ask(environment, key)
            self.settings[name] = _setting(value)
            return value

        return asked

    def _going_through(self, through):
        """Some packages copy every setting when they are imported, also the ones that are new with each start. That says nothing about the
        building. A program of the building that does it may use any of them"""

        def gone_through(environment):
            asker = _asker()
            if not _its_own(asker):
                self.beyond.add("it goes through all settings")
            elif through.__name__ == "__iter__":
                self.copied = dict.fromkeys(through(environment), asker)
            return through(environment)

        return gone_through

    def note(self, path, to):
        if not self.over and isinstance(path, (str, bytes, os.PathLike)):
            path = os.path.abspath(os.fsdecode(path))
            if not _its_own(path) and (to not in (self.look, self.open) or path not in self.wrote):
                to(path)

    def look(self, path):
        self.looked.setdefault(path, _state(path))

    def open(self, path):
        self.opened.setdefault(path, _state(path))

    def hear(self, event, about):
        if event == "open":
            path, mode, flags = about
            writes = set(mode) & set("wax+") if isinstance(mode, str) else (flags or 0) & WRITES
            self.note(path, self.wrote.add if writes else self.open)
        elif event in ("os.listdir", "os.scandir"):
            self.note("." if about[0] is None else about[0], (self.listed if event == "os.listdir" else self.scanned).add)
        elif event == "os.mkdir":
            self.note(about[0], self.wrote.add)
        elif event == "os.rename":  # a file that is written aside and put in its place
            self.note(about[1], self.wrote.add)
        elif event == "ctypes.dlopen":  # a library: one of Python's or of the system, or a file like any other
            if isinstance(about[0], str) and os.sep in about[0]:
                self.note(about[0], self.open)
        elif (what := f"import {about[0]}" if event == "import" else event) in BEYOND and not self.over:
            self.beyond.add(BEYOND[what])

    def record(self):
        """What the answer stands on. Whatever changed while the program was looking at it belongs to no answer"""
        self.over = True
        if threading.active_count() > 1:
            self.beyond.add("a part of it still runs")
        looked = {p: s for p, s in self.looked.items() if p not in self.wrote}
        opened = {p: s for p, s in self.opened.items() if p not in self.wrote}
        if any(_state(p) != s for p, s in [*looked.items(), *opened.items()]):
            self.beyond.add("something changed while it was looking")
        own = {}  # what it put into each folder itself
        for path in self.wrote:
            own.setdefault(os.path.dirname(path), []).append(os.path.basename(path))
        return dict(
            read={p: _content(p) for p in sorted({_source(p) for p in opened})},
            looked=dict(sorted(looked.items())),
            wrote={p: _content(p) for p in sorted(self.wrote) if not os.path.isdir(p) and os.path.exists(p)},
            listed={p: [_names(p, own.get(p, ())), sorted(own.get(p, ()))] for p in sorted(self.listed)},
            scanned={p: [_entries(p, own.get(p, ())), sorted(own.get(p, ()))] for p in sorted(self.scanned)},
            settings=self.settings,
            beyond=sorted(self.beyond),
        )


def _source(path):
    """What Python made of a program stands for the program"""
    folder, name = os.path.split(path)
    if name.endswith(".pyc") and os.path.basename(folder) == "__pycache__":
        return os.path.join(os.path.dirname(folder), name.split(".")[0] + ".py")
    return path


def changed(record, command, environment):
    """Why this program has to be asked again, or nothing when its last answer still holds"""
    if record["command"] != list(command):
        return "it is asked something else"
    if record["beyond"]:
        return record["beyond"][0]
    if record["python"] != python():
        return "Python or its packages have changed"
    for path, was in [*record["read"].items(), *record["wrote"].items()]:
        if _content(path) != was:
            return f"{path} has changed"
    for path, was in record["looked"].items():
        if _state(path) != was:
            return f"{path} is not as it was"
    for kind, now in (("listed", _names), ("scanned", _entries)):
        for path, (was, own) in record[kind].items():
            if now(path, own) != was:
                return f"the folder {path} holds other files"
    for key, was in record["settings"].items():
        if _setting(environment.get(key)) != was:
            return f"the setting {key} has changed"
    return ""


def last_answer(file, command, environment):
    """(what this program said when it passed, "") if that still holds; otherwise (None, why it has to be asked again)"""
    try:
        with open(file, encoding="utf-8") as was:
            record = json.load(was)
        why = changed(record, command, environment) if "said" in record else "it did not pass when it was last asked"
    except (OSError, ValueError, KeyError):
        why = "it was never asked"
    return (None, why) if why else (record["said"], "")


def keep(file, command, said):
    """Puts the answer of a program that passed beside what it stands on"""
    if os.path.exists(file):
        with open(file, encoding="utf-8") as was:
            record = json.load(was)
        _write(file, dict(record, command=list(command), said=said))


def _write(file, record):
    with open(file, "w", encoding="utf-8") as to:
        to.write(json.dumps(record, indent=1) + "\n")


def _start(program):
    """As Python starts a file itself: the program knows its full path, to find its neighbours, and its name as it was called"""
    path = os.path.abspath(program)
    with io.open_code(path) as file:
        code = compile(file.read(), path, "exec")
    sys.modules["__main__"] = home = types.ModuleType("__main__")
    home.__file__ = path
    exec(code, home.__dict__)


def main():
    file, program, *more = sys.argv[1:]
    file = os.path.abspath(file)
    os.makedirs(os.path.dirname(file), exist_ok=True)
    if os.path.exists(file):
        os.remove(file)
    stands_on = python()
    module = more.pop(0) if program == "-m" else None
    sys.argv = [module or program, *more]
    sys.path[0] = os.getcwd() if module else os.path.dirname(os.path.abspath(program))
    watch = Watch()
    atexit.register(lambda: _write(file, dict(watch.record(), python=stands_on)))  # the first to be registered is the last to run
    watch.begin()
    if module:
        runpy.run_module(module, run_name="__main__", alter_sys=True)
    else:
        _start(program)


if __name__ == "__main__":
    main()
