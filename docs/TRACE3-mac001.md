Trace3: battery probe returned is the last visible line on trace2. Audio entry
and tick were not visible. APFS checkpoint discovery alone does not prove mount.
Check console scrolling as well as probe progress: the last line is at the bottom.

Boot the normal mac001 image (ufsroot=hfs, data-persist=2, no reset).
Framebuffer squares encode stage low bit first: 1 initial, 101–112 audio
caller, 120–139 audio worker. Both writers share the row. The tick square
is drawn before IOLog every five seconds; a blocked IOLog can stop later ticks.
No visible square is inconclusive if mapping failed or console output overwrote it.
