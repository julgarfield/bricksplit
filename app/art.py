"""Isometric brick artwork for the scanner."""


def brick(x, y, scale, angle, colors, n=3, m=2):
    light, base, mid, shadow = colors

    def pt(i, j):
        return (i - j) * 40, (i + j) * 19

    X, Y = pt(n, m)
    A, B = pt(n, 0)
    C, D = pt(0, m)
    seq = f'<g transform="translate({x} {y}) rotate({angle}) scale({scale})">'
    seq += f'<path fill="{shadow}" stroke="{shadow}" stroke-width="4" stroke-linejoin="round" d="M {C} {D} L0 0 {A} {B} v48 L{X} {Y + 48} {C} {D + 48}Z"/>'
    seq += f'<path fill="{mid}" d="M{C - 2} {D} L{X} {Y} v50 L{C - 2} {D + 49}Z"/>'
    seq += f'<path fill="{light}" stroke="{light}" stroke-width="4" stroke-linejoin="round" d="M0 0 L{A} {B} {X} {Y} {C} {D} Z"/>'
    seq += f'<path d="M{C} {D} L{X} {Y} {A} {B}" stroke="white" stroke-opacity=".5" fill="none" stroke-width="2"/>'
    for i in range(n):
        for j in range(m):
            u, v = pt(i + 0.5, j + 0.5)
            seq += f'<ellipse cx="{u + 3}" cy="{v + 3}" rx="20" ry="9" fill="{shadow}" opacity=".3"/><path fill="{base}" d="M{u - 17} {v - 12}h34v12a17 8 0 0 1-34 0Z"/><ellipse cx="{u}" cy="{v - 12}" rx="17" ry="8" fill="{light}" stroke="#ffffff" stroke-opacity=".45" stroke-width="1.5"/>'
    return seq + "</g>"


if __name__ == "__main__":
    from pathlib import Path

    red = ["#ff8268", "#ed4932", "#ff5c42", "#d93525"]
    yellow = ["#ffe669", "#faaa00", "#ffc318", "#ee8c00"]
    aqua = ["#72edda", "#12b8b2", "#29cebe", "#00999d"]
    white = ["#ffffff", "#bdcffc", "#e3eaff", "#9aafea"]
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300"><g fill="none" stroke="white" stroke-width="5" opacity=".76" stroke-linecap="round"><path d="M69 71V48Q69 37 80 37H104M295 37H319Q330 37 330 48V71M69 226V250Q69 261 80 261H104M295 261H319Q330 261 330 250V226"/></g>'
    svg += (
        brick(169, 142, 0.96, -7, aqua, 3, 2)
        + brick(226, 95, 1.04, 5, red, 2, 3)
        + brick(170, 33, 1, -8, yellow)
    )
    svg += brick(335, 143, 0.50, 18, white, 1, 1) + brick(
        63, 100, 0.44, -21, white, 1, 1
    )
    Path("app/static/scan.svg").write_text(svg + "</svg>")
