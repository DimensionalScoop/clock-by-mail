
write a simple telegram bot. it should produce images (preferably in a vector format) of "blades in the dark" clocks and keep track of their progress.

commands:
/create, /new, /c [size] [name] [--persist] should create a new clock. a clock consists of a name (e.g. "Room catches on fire") and a number of segments (size, defaults to four if not specified). The clock is represented by a circle divided into equally-sized segments. the segments can be colored in to signify progress.
running example: /c 6 Room catches on fire  creates a clock with 6 segments.
The --persist flag is optional and should set an internal flag (see below).

/tick [optional number, defaults to 1] [name of the clock]
this adds progress to the clock. e.g. /tick 2 fire progresses the "Room catches on fire" clock by 2, filling in 1/3 of the clock. It should still work when the name has been shortened or misstyped; use a fuzzy search to find the closest named clock, but reject commands that are too ambiguous

/undo: undo the last clock creation or ticking by that user.

/clear /remove /rm /delete [name]: remove the named clock. specifying --all should remove all clocks that do not have the --persist flag.

every time something changes, send an updated image of all clocks. group clocks with the --persist flag into its own row.

please make sure to write maintainable python code. use comments only to explain why you are doing stuff, not what your're doing. add asserts in sensible places. keep all doc strings as short as possible. use functions or classes to break down the code into readable chunks. be pythonic. write code that is easy to test.
