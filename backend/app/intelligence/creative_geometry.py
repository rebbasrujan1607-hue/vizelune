"""Port aware orthogonal routing for trusted diagram primitives."""
import heapq


def port(node, side, signal=None):
    s = node.scale
    if node.kind == "bit":
        return (node.x + (27 if side == "out" else -27)*s,node.y)
    if node.kind != "gate":
        raise ValueError("Only gates and signals have ports")
    if side == "out":
        return (node.x + (110 if node.binding.startswith("not") else 95)*s,node.y)
    upper = {"and1_gate":"notA","and2_gate":"A","or_gate":"term1","main_gate":"A"}
    lower = {"and1_gate":"B","and2_gate":"notB","or_gate":"term2","main_gate":"B"}
    dy = -30 if upper.get(node.binding) == signal else 30 if lower.get(node.binding) == signal else 0
    inset = (-88 if node.binding.startswith(("and","not")) else
             -65 if node.binding == "main_gate" else -56)
    return (node.x+inset*s,node.y+dy*s)


def envelope(node, pad=8):
    s,x,y = node.scale,node.x,node.y
    if node.kind == "gate":
        return (x-102*s-pad,y-76*s-pad,x+112*s+pad,y+76*s+pad)
    if node.kind == "bit":
        return (x-32*s-pad,y-64*s-pad,x+32*s+pad,y+32*s+pad)
    if node.kind == "table":
        return (x-82*s-pad,y-110*s-pad,x+82*s+pad,y+110*s+pad)
    width = (150 if node.kind == "formula" else max(30,len(node.label)*9))*s
    return (x-width-pad,y-20*s-pad,x+width+pad,y+20*s+pad)


def crosses(a, b, box):
    x0,y0,x1,y1 = box
    if a[0] == b[0]:
        return x0 < a[0] < x1 and max(min(a[1],b[1]),y0) < min(max(a[1],b[1]),y1)
    if a[1] == b[1]:
        return y0 < a[1] < y1 and max(min(a[0],b[0]),x0) < min(max(a[0],b[0]),x1)
    return True


def simplify(points):
    out = []
    for p in points:
        if out and p == out[-1]:
            continue
        if len(out) >= 2 and ((out[-2][0] == out[-1][0] == p[0])
                              or (out[-2][1] == out[-1][1] == p[1])):
            out[-1] = p
        else:
            out.append(p)
    return out


def route(source, target, signal, nodes, style):
    a,b = port(source,"out",signal),port(target,"in",signal)
    obstacles = [envelope(n) for n in nodes if n.id not in (source.id,target.id)]
    if style == "straight" and a[1] == b[1] and not any(crosses(a,b,o) for o in obstacles):
        return [a,b]
    # Short leads preserve the direction at each gate port.
    start,end = (a[0]+12,a[1]),(b[0]-12,b[1])
    xs = sorted({start[0],end[0],*(v for box in obstacles for v in (box[0],box[2]))})
    ys = sorted({start[1],end[1],*(v for box in obstacles for v in (box[1],box[3]))})
    origin,goal = (xs.index(start[0]),ys.index(start[1])),(xs.index(end[0]),ys.index(end[1]))
    queue,dist,prev = [(0,origin,0)],{(origin,0):0},{}
    reached = None
    while queue:
        cost,pos,axis = heapq.heappop(queue)
        if cost != dist.get((pos,axis)):
            continue
        if pos == goal:
            reached = (pos,axis)
            break
        x,y = pos
        for xx,yy,di in ((x-1,y,1),(x+1,y,1),(x,y-1,2),(x,y+1,2)):
            if not 0 <= xx < len(xs) or not 0 <= yy < len(ys):
                continue
            p,q = (xs[x],ys[y]),(xs[xx],ys[yy])
            if any(crosses(p,q,o) for o in obstacles):
                continue
            nxt = ((xx,yy),di)
            value = cost+abs(p[0]-q[0])+abs(p[1]-q[1])+(18 if axis and axis != di else 0)
            if value < dist.get(nxt,float("inf")):
                dist[nxt],prev[nxt] = value,(pos,axis)
                heapq.heappush(queue,(value,(xx,yy),di))
    if reached is None:
        raise ValueError("No safe diagram route")
    points = []
    while reached in prev:
        (x,y),_ = reached
        points.append((xs[x],ys[y]))
        reached = prev[reached]
    points.append(start)
    return simplify([a,*reversed(points),b])
