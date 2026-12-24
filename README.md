# ImageSimplifier

Simplifies the colors of PNG illustrations: similar colors are merged into exactly one
color, which makes the images easy to edit in programs such as Paint. Requires only
Python 3.10 or later, no additional packages.

## Graphical user interface

```
python -m image_simplifier
```

The browser opens with three views: the original, the result and the color groups in
random colors. Everything runs locally, no images are sent to the internet.

![The web app showing the original, the result and the color groups side by side](docs/screenshot.png)

| Slider                 | Effect                                                                                                                      |
| ---------------------- | --------------------------------------------------------------------------------------------------------------------------- |
| Color tolerance        | The higher the value, the more different the colors that are merged.                                                        |
| Edge cleanup           | Removes narrow seams of mixed colors along blurry edges. High values may also remove narrow areas of color; 0 = off.         |
| Remove specks          | Areas with fewer pixels than this join their surroundings. High values also remove small details; 0 = off.                  |
| Transparency threshold | Pixels with a lower opacity become fully transparent, all others fully opaque.                                              |

## Command line

```
python -m image_simplifier image.png result.png --tolerance 15
```

Without a target file, the result is saved as `image_simplified.png`. Use `--help` to
see all options.

## How it works

1. `png_codec` reads the PNG file.
2. `color_clustering` turns the most frequent colors into group colors and assigns all
   colors to them whose perceived difference (CIELAB) is within the tolerance.
3. `edge_cleanup` adds mixed colors along edges to the more similar side. Outlines that
   are darker or lighter than both of their sides are kept.
4. `speck_cleanup` merges tiny specks into the surrounding area.

Interlaced PNG files are not supported.

## Tests

```
python -m unittest
```

## License

[BSD Zero Clause License](LICENSE): use, change and share this software for any purpose,
without any conditions.
