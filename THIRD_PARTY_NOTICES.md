# Third-party references

This project implements the publicly documented behavior of:

- Jonathan DotCel's NOTPSXSerial / NoPS transfer client:
  <https://github.com/JonathanDotCel/NOTPSXSerial>
- UniROM:
  <https://unirom.github.io/>
- ps1-bare-metal's PS-EXE build approach:
  <https://github.com/spicyjpeg/ps1-bare-metal>
- PSX-SPX's SIO and BIOS documentation:
  <https://psx-spx.consoledev.net/>

The NoPS repository is licensed under MPL-2.0. No NoPS source file is included
in this project; its command tags, metadata order, chunk size, and checksum
behavior are interoperability facts. The implementation here was written
independently in C and Python.

The minimal build layout and ELF conversion approach are adapted from
ps1-bare-metal, whose permissive license is compatible with this project's
license.

