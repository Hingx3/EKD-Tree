from __future__ import annotations
import json
import math
from typing import List

# DO NOT MODIFY!
class Datum():
    def __init__(self,
                 coords : tuple[int],
                 code   : str):
        self.coords = coords
        self.code   = code
    def to_json(self) -> dict:
        dict_repr = {'coords':self.coords,'code':self.code}
        return(dict_repr)

# DO NOT MODIFY!
class NodeInternal():
    def  __init__(self,
                  splitindex : int,
                  splitvalue : float,
                  leftchild,
                  rightchild):
        self.splitindex = splitindex
        self.splitvalue = splitvalue
        self.leftchild  = leftchild
        self.rightchild = rightchild

# DO NOT MODIFY!
class NodeLeaf():
    def  __init__(self,
                  data : List[Datum]):
        self.data = data

class EKDtree():
    # DO NOT MODIFY.
    def  __init__(self,
                  splitmethod : str,
                  k           : int,
                  m           : int,
                  root        : NodeLeaf = None):
        self.k    = k
        self.m    = m
        self.splitmethod = splitmethod
        self.root = root

    # For the tree rooted at root, dump the tree to stringified JSON object and return.
    # DO NOT MODIFY.
    def dump(self) -> str:
        def _to_dict(node) -> dict:
            if isinstance(node,NodeLeaf):
                # Sort the data by code so you there's no ambiguity.
                sd = sorted(node.data, key = lambda x:x.code)
                return {
                    "points": [str({'coords': datum.coords,'code': datum.code}) for datum in sd]
                }
            else:
                return {
                    "splitindex" : node.splitindex,
                    "splitvalue" : node.splitvalue,
                    "l"          : (_to_dict(node.leftchild)  if node.leftchild  is not None else None),
                    "r"          : (_to_dict(node.rightchild) if node.rightchild is not None else None)
                }
        if self.root is None:
            dict_repr = {}
        else:
            dict_repr = _to_dict(self.root)
        return json.dumps(dict_repr,indent=2)
    


    # Helper utilities

    def _dist2(self, p: Tuple[int, ...], q: Tuple[int, ...]) -> float:
        return sum((pi - qi) ** 2 for pi, qi in zip(p, q))

    def _bbox_of(self, node):
        if isinstance(node, NodeLeaf):
            mins = [math.inf]*self.k
            maxs = [-math.inf]*self.k
            for d in node.data:
                for i,v in enumerate(d.coords):
                    mins[i] = min(mins[i], v)
                    maxs[i] = max(maxs[i], v)
            return mins,maxs
        else:
            lmin,lmax = self._bbox_of(node.leftchild)
            rmin,rmax = self._bbox_of(node.rightchild)
            mins = [min(lmin[i],rmin[i]) for i in range(self.k)]
            maxs = [max(lmax[i],rmax[i]) for i in range(self.k)]
            return mins,maxs

    def _point_box_dist2(self, p, mins, maxs):
        d2 = 0
        for i in range(self.k):
            if p[i] < mins[i]:
                d2 += (mins[i]-p[i])**2
            elif p[i] > maxs[i]:
                d2 += (p[i]-maxs[i])**2
        return d2

    def _choose_split_axis_and_value(self, points: List[Datum], depth: int):
        uniq_vals = []
        spreads = []
        for ax in range(self.k):
            vals = [d.coords[ax] for d in points]
            uniq = set(vals)
            uniq_vals.append(uniq)
            spreads.append((max(vals) - min(vals)) if vals else 0)

        if self.splitmethod == 'cycle':
            start = depth % self.k
            for t in range(self.k):
                ax = (start + t) % self.k
                if len(uniq_vals[ax]) >= 2:
                    return ax, None

            return 0, None

        order = sorted(range(self.k), key=lambda a: (-spreads[a], a))
        for ax in order:
            if len(uniq_vals[ax]) >= 2:
                return ax, None

        return 0, None

    def _split_leaf(self, leaf: NodeLeaf, depth: int):

        axis, _ = self._choose_split_axis_and_value(leaf.data, depth)

        order = list(range(axis, self.k)) + list(range(0, axis))
        def axis_first_key(d):
            return tuple(d.coords[i] for i in order) + (d.code,)

        sorted_data = sorted(leaf.data, key=axis_first_key)
        n   = len(sorted_data)
        mid = n // 2

        left_data  = sorted_data[:mid]
        right_data = sorted_data[mid:]

        vals = [d.coords[axis] for d in sorted_data]

        if n % 2 == 0:
            splitvalue = (vals[mid - 1] + vals[mid]) / 2.0
        else:
            splitvalue = float(vals[mid])

        if not left_data:
            left_data.append(right_data.pop(0))
        if not right_data:
            right_data.append(left_data.pop())

        return NodeInternal(axis, float(splitvalue), NodeLeaf(left_data), NodeLeaf(right_data))
    
    def _merge_if_small(self,node):
        if isinstance(node,NodeInternal):
            l,r=node.leftchild,node.rightchild
            if isinstance(l,NodeLeaf) and isinstance(r,NodeLeaf):
                if len(l.data)+len(r.data)<=self.m:
                    return NodeLeaf(l.data+r.data)
        return node

    # Insert the Datum with the given code and coords into the tree.
    # The Datum with the given coords is guaranteed to not be in the tree.
    def insert(self,point:tuple[int],code:str):
        d = Datum(point, code)
        if self.root is None:
            self.root = NodeLeaf([d])
            return
        def rec(node, depth):
            if isinstance(node, NodeLeaf):
                node.data.append(d)
                if len(node.data) > self.m:
                    return self._split_leaf(node, depth)
                return node
            # 改成严格 <
            if point[node.splitindex] < node.splitvalue:
                node.leftchild = rec(node.leftchild, depth + 1)
            else:
                node.rightchild = rec(node.rightchild, depth + 1)
            return node
        self.root = rec(self.root, 0)

    # Delete the Datum with the given point from the tree.
    # The Datum with the given point is guaranteed to be in the tree.
    def delete(self,point:tuple[int]):
        def point_in_box(p, mins, maxs):
            for i in range(self.k):
                if p[i] < mins[i] or p[i] > maxs[i]:
                    return False
            return True

        def rec(node):
            if isinstance(node, NodeLeaf):
                before = len(node.data)
                node.data = [d for d in node.data if d.coords != point]
                return node, (len(node.data) != before)

            lmins, lmaxs = self._bbox_of(node.leftchild)
            rmins, rmaxs = self._bbox_of(node.rightchild)

            inL = point_in_box(point, lmins, lmaxs)
            inR = point_in_box(point, rmins, rmaxs)

            removed = False
            if inL and not inR:
                node.leftchild, removed = rec(node.leftchild)
            elif inR and not inL:
                node.rightchild, removed = rec(node.rightchild)
            else:
                node.leftchild, removed = rec(node.leftchild)
                if not removed:
                    node.rightchild, removed = rec(node.rightchild)

            if isinstance(node.leftchild, NodeLeaf) and len(node.leftchild.data) == 0:
                node.leftchild = None
            if isinstance(node.rightchild, NodeLeaf) and len(node.rightchild.data) == 0:
                node.rightchild = None
            if node.leftchild is None and node.rightchild is not None:
                return node.rightchild, removed
            if node.rightchild is None and node.leftchild is not None:
                return node.leftchild, removed
            if node.leftchild is None and node.rightchild is None:
                return None, removed

            return node, removed

        new_root, _ = rec(self.root)
        self.root = new_root
        if isinstance(self.root, NodeLeaf) and len(self.root.data) == 0:
            self.root = None

    # Find the k nearest neighbors to the line.
    def knnquery(self,k:int,point:tuple[int]) -> str:
        # The next two lines just make it run.
        leaveschecked=[0]
        best=[]

        def push(d):
            d2 = sum((pi - qi) * (pi - qi) for pi, qi in zip(point, d.coords))
            best.append((d2, d.code, d))
            best.sort(key=lambda t: (t[0], t[1]))
            if len(best) > k:
                best.pop()

        def box_dist2(p, mins, maxs):
            acc = 0
            for i in range(self.k):
                if p[i] < mins[i]:
                    d = mins[i] - p[i]
                    acc += d * d
                elif p[i] > maxs[i]:
                    d = p[i] - maxs[i]
                    acc += d * d
            return acc

        def maybe_improves(mins, maxs):
            if len(best) < k:
                return True
            return box_dist2(point, mins, maxs) <= best[-1][0]

        def rec(node):
            if isinstance(node, NodeLeaf):
                leaveschecked[0] += 1
                for d in node.data:
                    if len(best) < k:
                        push(d)
                    else:
                        worst_d2, worst_code, _ = best[-1]
                        d2 = sum((pi - qi) * (pi - qi) for pi, qi in zip(point, d.coords))
                        if d2 < worst_d2 or (d2 == worst_d2 and d.code < worst_code):
                            push(d)
                return

            lmins, lmaxs = self._bbox_of(node.leftchild)
            rmins, rmaxs = self._bbox_of(node.rightchild)
            dl = box_dist2(point, lmins, lmaxs)
            dr = box_dist2(point, rmins, rmaxs)

            if dl <= dr:
                first, fmins, fmaxs = node.leftchild,  lmins, lmaxs
                second, smins, smaxs = node.rightchild, rmins, rmaxs
            else:
                first, fmins, fmaxs = node.rightchild, rmins, rmaxs
                second, smins, smaxs = node.leftchild,  lmins, lmaxs

            if maybe_improves(fmins, fmaxs):
                rec(first)

            if maybe_improves(smins, smaxs):
                rec(second)

        if self.root is not None:
            rec(self.root)

        knnlist = [t[2] for t in best]
        # Do not modify the return
        return(json.dumps({"leaveschecked":leaveschecked[0],"points":[str({'coords': datum.coords,'code': datum.code}) for datum in knnlist]},indent=2))

    # Find all points in the querybox.
    def rangequery(self,querybox:List) -> str:
        # The next two lines just make it run.
        leaveschecked=[0]
        rangelist=[]
        mins = [querybox[i] for i in range(0, 2*self.k, 2)]
        maxs = [querybox[i] for i in range(1, 2*self.k, 2)]

        def overlap(a_min, a_max, b_min, b_max):
            for i in range(self.k):
                if a_min[i] > b_max[i] or a_max[i] < b_min[i]:
                    return False
            return True

        def in_box(p):
            return all(mins[i] <= p[i] and p[i] <= maxs[i] for i in range(self.k))

        def rec(node):
            if node is None:
                return
            if isinstance(node, NodeLeaf):
                leaveschecked[0] += 1
                for d in node.data:
                    if in_box(d.coords):
                        rangelist.append(d)
                return

            if node.leftchild is not None:
                lmins, lmaxs = self._bbox_of(node.leftchild)
                if overlap(mins, maxs, lmins, lmaxs):
                    rec(node.leftchild)

            if node.rightchild is not None:
                rmins, rmaxs = self._bbox_of(node.rightchild)
                if overlap(mins, maxs, rmins, rmaxs):
                    rec(node.rightchild)

        if self.root is not None:
            rec(self.root)

        rangelist.sort(key=lambda d: d.code)
        # Do not modify the return
        return(json.dumps({"leaveschecked":leaveschecked[0],"points":[str({'coords': datum.coords,'code': datum.code}) for datum in rangelist]},indent=2))