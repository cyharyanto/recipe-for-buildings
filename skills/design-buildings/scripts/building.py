"""A building as its checks see it: solids with names, and questions about them that have an answer or fail loudly."""

import typing

import trimesh


class Solid(typing.NamedTuple):
    """One closed body. The first two characters of its tag are the number of its layer."""

    group: str
    name: str
    tag: str
    mesh: trimesh.Trimesh
    look: dict

    @property
    def layer(self):
        return self.tag[:2]

    @property
    def lo(self):
        return self.mesh.bounds[0]

    @property
    def hi(self):
        return self.mesh.bounds[1]

    @property
    def middle(self):
        return self.mesh.bounds.mean(0)


class Building:
    """Solids that can be asked for. Asking for something that is not there stops the check that asked: it would otherwise pass because
    a name has changed, and nobody would know that it no longer looks."""

    def __init__(self, solids):
        self.solids = list(solids)

    def __iter__(self):
        return iter(self.solids)

    def __len__(self):
        return len(self.solids)

    def only(self, wanted):
        return Building(s for s in self.solids if wanted(s))

    def named(self, name):
        for s in self.solids:
            if s.name == name:
                return s
        raise LookupError(f"nothing here is called {name!r}")

    def starting(self, *starts):
        found = [s for s in self.solids if s.name.startswith(starts)]
        if not found:
            raise LookupError(f"nothing here is called {' or '.join(starts)} ...")
        return found

    def on(self, *layers):
        return self.only(lambda s: s.layer in layers)

    def off(self, *layers):
        return self.only(lambda s: s.layer not in layers)
