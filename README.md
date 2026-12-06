# Racing Game
A top-down, two-player online racing game I wrote in Python with pygame in 2019.

![Two cars racing on Map A, with bananas on the track](docs/media/gameplay.gif)

## Table of Contents
- [Introduction](#introduction)
  - [How this project came to be](#how-this-project-came-to-be)
  - [The game and the server](#the-game-and-the-server)
- [How to play](#how-to-play)
  - [Controls](#controls)
- [Features](#features)
  - [Name, menu and map select](#name-menu-and-map-select)
  - [Training mode](#training-mode)
  - [Online two-player races](#online-two-player-races)
  - [Bananas](#bananas)
  - [Developer view](#developer-view)
  - [Map B, the free-drive map](#map-b-the-free-drive-map)
- [How it works](#how-it-works)
  - [Driving physics](#driving-physics)
  - [Steering with a direction vector](#steering-with-a-direction-vector)
  - [Scrolling camera](#scrolling-camera)
  - [Walls, grass and checkpoints](#walls-grass-and-checkpoints)
  - [The network protocol](#the-network-protocol)
  - [The relay server](#the-relay-server)
- [Running it](#running-it)
- [Project structure](#project-structure)
- [Summary](#summary)
  - [Known issues](#known-issues)
  - [Credits](#credits)
- [Links](#links)

## Introduction
### How this project came to be
I made this game between October and December 2019. It took about 30 hours, it was written from scratch on top of pygame, and at the time it was my biggest project. (That's from the note I left at the top of `main.py`.)

It started as a car that drives around a single image of a track. Two earlier versions are still in the repo: `backup 17.10.2019.txt`, from 17 October 2019, has a simple menu and a single map, and `backup main.py` is a later step with the second map and the first networking code. The final version added a sign-in screen, music, bananas, a packet-loss counter and online races through a small relay server.

### The game and the server
The project is two Python scripts:
- **`main.py`** is the game. You type a name, then either **Train** alone on a map of your choice or **Play Online** against another player.
- **`server.py`** is a tiny UDP server that sits between two players. Each player's game sends its car's position about 40 times a second, and the server answers with the other player's latest position.

## How to play
Type a name (4 to 10 characters) and press Enter. In the menu, pick **Train** to race alone or **Play Online** to race someone else. A race on Map A is decided by laps: drive through every checkpoint in order, clockwise around the lake, and the lap counter in the top-left goes up each time you cross the finish line.

### Controls
| Key | Action |
|---|---|
| <kbd>↑</kbd> | Accelerate |
| <kbd>↓</kbd> | Brake, then reverse |
| <kbd>←</kbd> <kbd>→</kbd> | Steer (only works once the car is moving) |
| <kbd>Space</kbd> | Drop a banana behind you (one at a time, it lasts 3 seconds) |
| <kbd>=</kbd> | Toggle the developer view (walls, grass and the next checkpoint) |
| <kbd>Esc</kbd> | Back to the menu |

In the menus, use the mouse to click buttons, and the keyboard to type your name and the server IP.

## Features
### Name, menu and map select
The game opens on a blank screen where you type your name. The menu has **Play Online**, **Train**, and a **Music** toggle (there is menu music and separate race music). Buttons light up when the mouse is over them, and the map buttons show a small preview of each map.

![Typing a name, the main menu and the map select screen](docs/media/menus.gif)

| Main menu | Map select |
|---|---|
| ![Main menu](docs/media/main-menu.png) | ![Map select](docs/media/map-select.png) |

### Training mode
Training is a solo race on the map you choose. Map A is a 2000×2000 track around a lake, with grass on both sides. The top-left shows your lap count, the top-right your frame rate, and the bottom-left a timer in seconds.

![A full lap of Map A in training mode](docs/media/training-lap.gif)

### Online two-player races
**Play Online** asks for the server's IP. Once you press Enter, the game sends a first packet to the server and the race starts on Map A. Your car is the blue one with your name in green, and the other player is the red car with their name in red. The HUD also shows a live **Packet Loss** figure.

![Joining an online race](docs/media/join-online.gif)

Here is the same race from both players' screens at the same moment. The left screen belongs to `eyal`, who is ahead, and the right one to `guest`, who is chasing:

![The same online race seen from both players' screens](docs/media/split-screen.gif)

| Server IP screen | Racing online |
|---|---|
| ![Enter Server IP screen](docs/media/server-ip.png) | ![Two cars on the top straight](docs/media/multiplayer.png) |

### Bananas
Press <kbd>Space</kbd> to drop a banana where your car is. In an online race the banana also shows up on the other player's screen, and if they drive over it in the next 3 seconds their steering becomes twice as twitchy for 2 seconds, which is usually enough to put them into the barrier.

![The chasing car drives into bananas dropped by the leader](docs/media/banana.gif)

### Developer view
Press <kbd>=</kbd> during a race to draw the invisible parts of the map on top of it: the wall (black), the grass that slows you down (green) and the next checkpoint you need to drive through (blue). In the code it sits under `# -- Developer Keys --#`.

![The developer view: walls, grass and the next checkpoint](docs/media/developer-view.gif)

### Map B, the free-drive map
Map B is a 1000×2000 test floor with no walls, grass or checkpoints, so laps never count. It's a sandbox for trying out the car's handling.

![Driving on Map B](docs/media/map-b.png)

## How it works
Everything runs in one `while` loop that waits 30 ms per frame (about 30 frames a second), reads the keyboard, moves the car, checks collisions and redraws the screen. A couple of background threads count seconds for the timer and handle the network.

### Driving physics
The car only has one speed value, `vel`. Holding <kbd>↑</kbd> adds 2.5 to it every frame, and every frame it loses 8% of itself to friction (`col = 0.08`), so the top speed settles where the two are equal, at about 31 pixels a frame. Reversing accelerates at half the rate:

```python
# -- Check Calculate Speed --#
if player1.vel > 0:
    if player1.vel < 1:
        player1.vel = 0
    else:
        player1.vel -= player1.vel * player1.col
...
if keys[pygame.K_UP]:
    player1.vel += player1.speed
    pygame.mixer.music.unpause()
if keys[pygame.K_DOWN]:
    player1.vel -= player1.speed / 2
```

### Steering with a direction vector
The car's heading isn't stored as an angle. It is a vector `(dir_x, dir_y)` whose parts always add up to 100 in absolute value, starting at `(0, 100)` (straight up). Each frame you hold an arrow key, 5 is moved from one part to the other, walking the vector around a diamond in 80 steps. The speed is then split along that vector:

```python
if keys[pygame.K_RIGHT] and player1.vel > 5 or keys[pygame.K_RIGHT] and player1.vel < -5:

    if dir_y + angle <= 100 and dir_x < 0 and dir_y >= 0:
        dir_y += angle
        dir_x += angle

    elif dir_y - angle >= 0 and dir_x >= 0:
        dir_x += angle
        dir_y -= angle
    ...
player1.vel_x = player1.vel * dir_x / 100
player1.vel_y = player1.vel * dir_y / 100
```

A side effect of the diamond is that the car is about 30% slower on a diagonal than on a straight. The sprite is rotated separately, by 4.5° per step, with a `blitRotate` helper that rotates the image around its center.

### Scrolling camera
The map is one big image, and the "camera" is just the offset (`map_width`, `map_height`) the image is drawn at. While there is map left to scroll, the car stays in the middle of the window and the map moves under it. Near an edge of the map, the map stops and the car itself moves across the screen. Everything else (walls, grass, checkpoints, bananas, the other car) is stored in map coordinates and drawn at its position plus that offset.

### Walls, grass and checkpoints
The track is described by rectangles on top of the image. Map A has one wall (the lake), three grass areas that add extra drag, and four checkpoints:

```python
wallA = wall(550, 500, 600, 500, black)
slowerA = slower(400, 350, 800, 850, green, 1.8)
slowerB = slower(1200, 350, 225, 700, green, 1.8)
slowerC = slower(500, 1200, 630, 160, green, 1.8)
check_point2 = check_point(700, 0, 100, 500)
check_point3 = check_point(1150, 900, 850, 100)
check_point4 = check_point(900, 1000, 100, 1000)
check_point5 = check_point(180, 530, 400, 100)
```

Only the next checkpoint counts, so you can't skip part of the track. Driving through the last one (the finish line) completes a lap. Driving into the lake throws the car back the way it came, and the edge of the map bounces it back at half its speed when you hit it head-on, or just slows it down when you scrape along it.

### The network protocol
Each player sends one short text packet over UDP about 40 times a second: the car's position on the map, its rotation and the player's name, with a `b` at the end on the one packet after a banana is dropped.

```python
data_out= str(int(x -map_width)) +"%" + str(int(y- map_height))  + "$" + str(int(rotation)) + "*" + nameP.msg + "&"
...
if self_banana and banana_sent==False:
    data_out+="b"
    banana_sent=True
```

A packet looks like `1544%201$270*eyal&b`. The receiving game parses it character by character up to each separator, draws the red car there, and places a banana at that spot if the `b` is present. Sending and receiving run in their own threads, so a slow network never freezes the game loop, and a third thread compares the packets sent and received each second for the packet-loss figure.

### The relay server
`server.py` binds UDP port 5555 and waits for two players. Each new address gets its own thread. Once both are connected, every packet from one player is stored and answered with the other player's latest packet:

```python
if addr ==addr_list[0]:
    players[0]=data.decode()
    s.sendto(str.encode(players[1]), addr)
elif currentPlayer ==2:
    players[1]=data.decode()
    s.sendto(str.encode(players[0]), addr)
```

When a player closes the game it sends `disconnect`, and the server resets itself for a new pair of players.

## Running it
You need Python 3 and pygame. The game was written on Python 3.7 in 2019, and still runs on Python 3.13 with pygame 2.6.

```sh
pip install pygame
cd "Racing Game"
python main.py
```

Run it from inside the `Racing Game` folder, because the images, maps and music are loaded with relative paths.

To race online, one computer runs the server and both players run the game:

```sh
cd "Racing Game"
python server.py      # listens on UDP port 5555
```

Then both players click **Play Online** and type the server's IP. Typing `1234` is a shortcut for `localhost`, for testing two games on one computer. Over the internet, UDP port 5555 needs to be forwarded to the server.

`main.spec` is the PyInstaller spec I used to build a Windows `.exe`, and `Racing Game.rar` is a compressed copy of the whole folder.

## Project structure
| Path | What it is |
|---|---|
| `Racing Game/main.py` | The game: menus, driving, collisions, laps, bananas and the network client |
| `Racing Game/server.py` | The UDP relay server for online races |
| `Racing Game/maps/` | The two maps, their menu previews in `mini/`, and an unused `test.png` |
| `Racing Game/Car.png`, `car2_red.png`, `banana.png`, `intro.png` | The player car, the opponent's car, the banana and the menu background |
| `Racing Game/music/` | Menu music (`track0.wav`) and race music (`track1.mp3`) |
| `Racing Game/backup main.py`, `backup server.py`, `backup 17.10.2019.txt`, `wall crashing.txt` | Earlier versions of the game and of the wall collision code |
| `Racing Game/main.spec` | PyInstaller build spec |
| `docs/media/` | Screenshots, GIFs and a video for this README |
| `docs/capture/drive.py` | The script that played the game to record them (see below) |

The screenshots and GIFs were recorded by running the real, unchanged `main.py` with a script that types into the menus and drives the car along waypoints, so they show the game exactly as it plays.

## Summary
Racing Game is a complete little game: menus, music, two maps, laps and checkpoints, bananas, and online races between two computers, built from scratch on pygame in about 30 hours. The game loop, the timer and the network code all run in separate threads that share the same global state. It has rough edges, listed below.

### Known issues
1. **A race is six laps, not five.** The counter shows `laps:5/5` on the last lap, but the race only ends when you finish the lap after that.
2. **The other player never learns the race is over.** When the winner finishes, their game closes its socket before sending `disconnect`, so the server and the other player keep waiting. The client has code for a `lost` message, but the server never sends it.
3. **The server handles a single race between two players** and resets only after it receives `disconnect`.
4. **The cars don't collide** with each other.
5. **Steering can lock during a banana drift.** While steering is doubled, some headings (for example almost straight up) match none of the turning rules, so the car can't turn one way until the 2 seconds are over.
6. **You can get stuck nose-first against the edge of the map.** Steering needs a speed above 5 and hitting the edge kills your speed, so the way out is to reverse with <kbd>↓</kbd>.
7. **The packet-loss figure isn't real packet loss.** It compares how many packets this game sent and received in the last second, and it isn't rounded, so it sometimes shows long decimals.
8. **Map B has no checkpoints**, so you can drive it but not race on it.

### Credits
From the credits in `main.py`:
- Some of the music: Nitayl Skill
- Aharon Hagever: Gever
- Letters: Matan
- Images: Kenny, from [OpenGameArt.org](https://opengameart.org/)

## Links
[Two-player race video (MP4, both screens side by side)](docs/media/two-player-race.mp4)

[Linkedin](https://www.linkedin.com/in/eyal-angel-480220227)
