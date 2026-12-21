import random
import pygame
from pathlib import Path

pygame.init()

WIDTH = 1160
HEIGHT = 800
screen = pygame.display.set_mode((WIDTH, HEIGHT))
pygame.display.set_caption("BATTLESHIP: Tactical Intelligence")
clock = pygame.time.Clock()

# Fonts

FONT_FOLDER = Path(__file__).resolve().parent / "assets" / "fonts"

TITLE_FONT = pygame.font.Font(FONT_FOLDER / "Syncopate-Regular.ttf", 62)
HEADING_FONT = pygame.font.Font(FONT_FOLDER / "PlusJakartaSans-ExtraBold.ttf", 24)
FONT = pygame.font.Font(FONT_FOLDER / "PlusJakartaSans-Medium.ttf", 20)
SMALL_FONT = pygame.font.Font(FONT_FOLDER / "PlusJakartaSans-Light.ttf", 16)


# Colors

BACKGROUND = (13, 22, 35)
PANEL = (23, 37, 55)
PANEL_LIGHT = (31, 49, 70)
WHITE = (240, 243, 247)
MUTED = (155, 174, 192)
BLUE = (35, 75, 110)
GRID = (75, 110, 140)
CYAN = (60, 190, 210)
GREEN = (70, 180, 130)
RED = (210, 65, 65)
ORANGE = (230, 165, 75)
SHIP_COLOUR = (100, 125, 148)
MISS_COLOUR = (165, 180, 192)

# Game Settings

BOARD_SIZE = 10
CELL_SIZE = 38
BOARD_WIDTH = BOARD_SIZE * CELL_SIZE

PLAYER_X = 85
ENEMY_X = 695
BOARD_Y = 205

# Standard Battleship fleet

SHIPS = [
    ("Carrier", 5),
    ("Battleship", 4),
    ("Cruiser", 3),
    ("Submarine", 3),
    ("Destroyer", 2),
]

AI_STRATEGIES = ["Easy", "Medium", "Hard"]
AI_DESCRIPTIONS = {
    "Easy": "Chooses random untried cells.",
    "Medium": "Targets nearby cells after a hit.",
    "Hard": "Uses placement probabilities to choose cells.",
}

# Buttons

MENU_BUTTONS = {
    "Easy": pygame.Rect(370, 285, 420, 72),
    "Medium": pygame.Rect(370, 390, 420, 72),
    "Hard": pygame.Rect(370, 495, 420, 72),
}
REPLAY_BUTTON = pygame.Rect(350, 535, 210, 58)
GAMEOVER_MENU_BUTTON = pygame.Rect(600, 535, 210, 58)
IN_GAME_MENU_BUTTON = pygame.Rect(1000, 710, 125, 44)


# Board and Ship Functions

def create_board():
    """Create an empty 10 x 10 board filled with zeros."""
    board = []
    for row in range(BOARD_SIZE):
        new_row = []
        for column in range(BOARD_SIZE):
            new_row.append(0)
        board.append(new_row)
    return board


def place_fleet_randomly(board):
    """Place all five ships randomly without overlap or out-of-bounds cells."""
    fleet = []

    for ship_name, ship_length in SHIPS:
        placed = False

        while not placed:
            orientation = random.choice(["H", "V"])
            start_row = random.randrange(BOARD_SIZE)
            start_column = random.randrange(BOARD_SIZE)
            coordinates = []
            valid = True

            for offset in range(ship_length):
                if orientation == "H":
                    row = start_row
                    column = start_column + offset
                else:
                    row = start_row + offset
                    column = start_column

                if row >= BOARD_SIZE or column >= BOARD_SIZE:
                    valid = False
                    break

                if board[row][column] != 0:
                    valid = False
                    break

                coordinates.append((row, column))

            if valid:
                for row, column in coordinates:
                    board[row][column] = 1

                fleet.append({
                    "name": ship_name,
                    "length": ship_length,
                    "coordinates": coordinates,
                    "sunk": False,
                })
                placed = True

    return fleet


def fire_shot(target_board, knowledge_board, row, column):
    """Fire at a cell and update the actual and knowledge boards."""
    if knowledge_board[row][column] != 0:
        return "already"

    if target_board[row][column] == 1:
        target_board[row][column] = 2
        knowledge_board[row][column] = 2
        return "hit"

    target_board[row][column] = 3
    knowledge_board[row][column] = 3
    return "miss"


def find_sunk_ship(fleet, board, row, column):
    """Return the ship just sunk by this shot, or None if it is not sunk."""
    for ship in fleet:
        if (row, column) in ship["coordinates"] and not ship["sunk"]:
            all_cells_hit = True

            for ship_row, ship_column in ship["coordinates"]:
                if board[ship_row][ship_column] != 2:
                    all_cells_hit = False
                    break

            if all_cells_hit:
                ship["sunk"] = True
                return ship

            break

    return None


def all_ships_sunk(fleet):
    """Return True when every ship in the fleet has been sunk."""
    for ship in fleet:
        if not ship["sunk"]:
            return False
    return True


def count_sunk_ships(fleet):
    count = 0
    for ship in fleet:
        if ship["sunk"]:
            count += 1
    return count


# AI Strategies

def random_choose_shot(knowledge_board):
    """Random Hunter: choose any cell that has not been attacked."""
    available_shots = []

    for row in range(BOARD_SIZE):
        for column in range(BOARD_SIZE):
            if knowledge_board[row][column] == 0:
                available_shots.append((row, column))

    if len(available_shots) == 0:
        return None

    return random.choice(available_shots)


def add_adjacent_targets(knowledge_board, target_queue, row, column):
    """Add untried cells directly above, below, left, and right of a hit."""
    neighbours = [
        (row - 1, column),
        (row + 1, column),
        (row, column - 1),
        (row, column + 1),
    ]

    for neighbour_row, neighbour_column in neighbours:
        inside_board = (
            0 <= neighbour_row < BOARD_SIZE
            and 0 <= neighbour_column < BOARD_SIZE
        )

        if inside_board and knowledge_board[neighbour_row][neighbour_column] == 0:
            if (neighbour_row, neighbour_column) not in target_queue:
                target_queue.append((neighbour_row, neighbour_column))


def tactical_choose_shot(knowledge_board, target_queue):
    """Tactical Hunter: try queued neighbours first, then use random targeting."""
    while len(target_queue) > 0:
        row, column = target_queue.pop(0)

        if knowledge_board[row][column] == 0:
            return (row, column)

    return random_choose_shot(knowledge_board)


def probability_choose_shot(knowledge_board, remaining_ships):
    """Probability Hunter: score cells covered by legal remaining-ship placements."""
    scores = create_board()

    for ship_length in remaining_ships:
        for row in range(BOARD_SIZE):
            for column in range(BOARD_SIZE):
                for orientation in ["H", "V"]:
                    coordinates = []
                    valid = True

                    for offset in range(ship_length):
                        if orientation == "H":
                            check_row = row
                            check_column = column + offset
                        else:
                            check_row = row + offset
                            check_column = column

                        if check_row >= BOARD_SIZE or check_column >= BOARD_SIZE:
                            valid = False
                            break

                        coordinates.append((check_row, check_column))

                    if not valid:
                        continue

                    # A possible ship placement cannot contain a known miss.
                    for check_row, check_column in coordinates:
                        if knowledge_board[check_row][check_column] == 3:
                            valid = False
                            break

                    if not valid:
                        continue

                    # Add probability weight to every untried cell in this placement.
                    for check_row, check_column in coordinates:
                        if knowledge_board[check_row][check_column] == 0:
                            scores[check_row][check_column] += 1

    best_score = -1
    best_shots = []

    for row in range(BOARD_SIZE):
        for column in range(BOARD_SIZE):
            if knowledge_board[row][column] == 0:
                if scores[row][column] > best_score:
                    best_score = scores[row][column]
                    best_shots = [(row, column)]
                elif scores[row][column] == best_score:
                    best_shots.append((row, column))

    if len(best_shots) == 0:
        return None

    return random.choice(best_shots)


def choose_ai_shot(strategy, knowledge_board, target_queue, remaining_ships):

    if strategy == "Easy":
        return random_choose_shot(knowledge_board)

    if strategy == "Medium":
        return tactical_choose_shot(knowledge_board, target_queue)

    if strategy == "Hard":
        return probability_choose_shot(knowledge_board, remaining_ships)


# Start & Reset

def start_game(strategy):
    """Create fresh boards, fleets, counters, and turn information."""
    player_board = create_board()
    enemy_board = create_board()

    player_fleet = place_fleet_randomly(player_board)
    enemy_fleet = place_fleet_randomly(enemy_board)

    return {
        "strategy": strategy,
        "player_board": player_board,
        "enemy_board": enemy_board,
        "player_knowledge": create_board(),
        "enemy_knowledge": create_board(),
        "player_fleet": player_fleet,
        "enemy_fleet": enemy_fleet,
        "target_queue": [],
        "remaining_ai_ships": [ship[1] for ship in SHIPS],
        "turn": "player",
        "ai_move_at": 0,
        "player_shots": 0,
        "ai_shots": 0,
        "message": "Your turn. Select a cell in ENEMY WATERS.",
        "message_colour": CYAN,
        "winner": None,
    }

def draw_text(text, font, colour, x, y, centered=False):
    text_image = font.render(text, True, colour)

    if centered:
        x -= text_image.get_width() // 2

    screen.blit(text_image, (x, y))

def draw_button(rectangle, text, mouse_position, base_colour=CYAN):
    """Draw a button and slightly brighten it when the mouse hovers over it."""
    if rectangle.collidepoint(mouse_position):
        button_colour = (85, 215, 225)
    else:
        button_colour = base_colour

    pygame.draw.rect(screen, button_colour, rectangle, border_radius=9)
    pygame.draw.rect(screen, WHITE, rectangle, width=1, border_radius=9)

    label = FONT.render(text, True, BACKGROUND)
    label_x = rectangle.centerx - label.get_width() // 2
    label_y = rectangle.centery - label.get_height() // 2
    screen.blit(label, (label_x, label_y))

def draw_board(x, y, board, board_title, reveal_ships, mouse_position=None, clickable=False):
    """Draw a Battleship board, including labels, cells, and grid lines."""
    draw_text(board_title, HEADING_FONT, WHITE, x, y - 65)

    letters = "ABCDEFGHIJ"

    # Column letters

    for column in range(BOARD_SIZE):
        letter = SMALL_FONT.render(letters[column], True, CYAN)
        screen.blit(letter, (x + column * CELL_SIZE + 13, y - 28))

    # Rows and cells

    for row in range(BOARD_SIZE):
        number = SMALL_FONT.render(str(row + 1), True, CYAN)
        screen.blit(number, (x - 28, y + row * CELL_SIZE + 11))

        for column in range(BOARD_SIZE):
            cell_x = x + column * CELL_SIZE
            cell_y = y + row * CELL_SIZE
            cell_value = board[row][column]

            cell_colour = BLUE

            if cell_value == 1 and reveal_ships:
                cell_colour = SHIP_COLOUR
            elif cell_value == 2:
                cell_colour = RED
            elif cell_value == 3:
                cell_colour = MISS_COLOUR

            cell_rect = pygame.Rect(cell_x, cell_y, CELL_SIZE, CELL_SIZE)
            pygame.draw.rect(screen, cell_colour, cell_rect)
            pygame.draw.rect(screen, GRID, cell_rect, width=1)

            # Add a hover outline to untried cells on the enemy board.
            if clickable and mouse_position is not None:
                if cell_rect.collidepoint(mouse_position) and cell_value == 0:
                    pygame.draw.rect(screen, CYAN, cell_rect, width=3)


def draw_menu():
    screen.fill(BACKGROUND)
    mouse_position = pygame.mouse.get_pos()

    draw_text("BATTLESHIP", TITLE_FONT, WHITE, WIDTH // 2, 95, centered=True)
    draw_text("TACTICAL INTELLIGENCE", HEADING_FONT, CYAN, WIDTH // 2, 150, centered=True)
    draw_text("Select Difficulty:", FONT, MUTED, WIDTH // 2, 215, centered=True)

    for strategy in AI_STRATEGIES:
        rectangle = MENU_BUTTONS[strategy]
        draw_button(rectangle, strategy, mouse_position)
        description = SMALL_FONT.render(AI_DESCRIPTIONS[strategy], True, MUTED)
        screen.blit(description, (rectangle.centerx - description.get_width() // 2, rectangle.bottom + 8))

    draw_text("Standard fleet: Carrier  |  Battleship  |  Cruiser  |  Submarine  |  Destroyer",
              SMALL_FONT, MUTED, WIDTH // 2, 630, centered=True)
    draw_text("Ships are placed randomly. Sink the entire enemy fleet to win.",
              SMALL_FONT, MUTED, WIDTH // 2, 660, centered=True)
    draw_text("Press ESC during a game to return to this menu.",
              SMALL_FONT, MUTED, WIDTH // 2, 700, centered=True)


def draw_game(game):
    screen.fill(BACKGROUND)
    mouse_position = pygame.mouse.get_pos()

    draw_text("BATTLESHIP", TITLE_FONT, WHITE, WIDTH // 2, 20, centered=True)
    draw_text("TACTICAL INTELLIGENCE", SMALL_FONT, CYAN, WIDTH // 2, 70, centered=True)
    draw_text("OPPONENT: " + game["strategy"], SMALL_FONT, MUTED, WIDTH // 2, 100, centered=True)

    draw_board(
        PLAYER_X, BOARD_Y, game["player_board"],
        "YOUR FLEET", True
    )

    draw_board(
        ENEMY_X, BOARD_Y, game["player_knowledge"],
        "ENEMY WATERS", False, mouse_position, True
    )

    # Fleet and shot statistics

    player_sunk = count_sunk_ships(game["player_fleet"])
    enemy_sunk = count_sunk_ships(game["enemy_fleet"])

    draw_text(
        f"Your ships remaining: {len(SHIPS) - player_sunk}/5",
        SMALL_FONT, MUTED, PLAYER_X, 600
    )
    draw_text(
        f"Enemy ships sunk: {enemy_sunk}/5",
        SMALL_FONT, MUTED, ENEMY_X, 600
    )

    draw_text(
        f"Your shots: {game['player_shots']}",
        SMALL_FONT, WHITE, PLAYER_X, 630
    )
    draw_text(
        f"AI shots: {game['ai_shots']}",
        SMALL_FONT, WHITE, ENEMY_X, 630
    )

    # Current turn indicator

    if game["turn"] == "player":
        turn_text = "YOUR TURN"
        turn_colour = GREEN
    else:
        turn_text = "AI THINKING..."
        turn_colour = ORANGE

    draw_text(turn_text, HEADING_FONT, turn_colour, WIDTH // 2, 660, centered=True)

    # Latest game message

    draw_text(
        game["message"], SMALL_FONT, game["message_colour"],
        WIDTH // 2, 695, centered=True
    )

    draw_button(IN_GAME_MENU_BUTTON, "MAIN MENU", mouse_position, base_colour=ORANGE)


def draw_game_over(game):
    """Draw a dim overlay with the winner and replay/menu buttons."""
    overlay = pygame.Surface((WIDTH, HEIGHT), pygame.SRCALPHA)
    overlay.fill((0, 0, 0, 175))
    screen.blit(overlay, (0, 0))

    panel_rect = pygame.Rect(285, 255, 590, 365)
    pygame.draw.rect(screen, PANEL, panel_rect, border_radius=16)
    pygame.draw.rect(screen, GRID, panel_rect, width=2, border_radius=16)

    if game["winner"] == "player":
        heading = "VICTORY!"
        heading_colour = GREEN
        detail = "You successfully sank the entire enemy fleet."
    else:
        heading = "DEFEAT"
        heading_colour = RED
        detail = "The AI sank your entire fleet."

    draw_text(heading, TITLE_FONT, heading_colour, WIDTH // 2, 315, centered=True)
    draw_text(detail, FONT, WHITE, WIDTH // 2, 390, centered=True)
    draw_text(
        f"Your shots: {game['player_shots']}     AI shots: {game['ai_shots']}",
        FONT, MUTED, WIDTH // 2, 445, centered=True
    )
    draw_text("Play another round or return to the menu.", SMALL_FONT, MUTED,
              WIDTH // 2, 485, centered=True)

    mouse_position = pygame.mouse.get_pos()
    draw_button(REPLAY_BUTTON, "PLAY AGAIN", mouse_position, base_colour=GREEN)
    draw_button(GAMEOVER_MENU_BUTTON, "MAIN MENU", mouse_position, base_colour=CYAN)


# Mouse-Board Coordinates

def get_board_cell(mouse_position, board_x, board_y):
    """Convert a mouse position into (row, column), or return None."""
    mouse_x, mouse_y = mouse_position

    inside_x = board_x <= mouse_x < board_x + BOARD_WIDTH
    inside_y = board_y <= mouse_y < board_y + BOARD_WIDTH

    if inside_x and inside_y:
        column = (mouse_x - board_x) // CELL_SIZE
        row = (mouse_y - board_y) // CELL_SIZE
        return (row, column)

    return None


# Player Turn

def player_fire(game, row, column):
    result = fire_shot(
        game["enemy_board"],
        game["player_knowledge"],
        row,
        column,
    )

    if result == "already":
        game["message"] = "You already fired at that cell. Choose another."
        game["message_colour"] = ORANGE
        return False

    game["player_shots"] += 1

    if result == "hit":
        sunk_ship = find_sunk_ship(game["enemy_fleet"], game["enemy_board"], row, column)

        if sunk_ship is not None:
            game["message"] = f"HIT! You sank the enemy {sunk_ship['name']}!"
        else:
            game["message"] = "HIT! You struck an enemy ship."

        game["message_colour"] = RED
    else:
        game["message"] = "MISS! There was no ship at that location."
        game["message_colour"] = MISS_COLOUR

    # Check whether the player has won.
    if all_ships_sunk(game["enemy_fleet"]):
        game["winner"] = "player"
        return True

    # Every valid shot passes the turn to the AI, including a hit.
    game["turn"] = "ai"
    game["ai_move_at"] = pygame.time.get_ticks() + 650
    return True


# AI Turn

def ai_take_turn(game):
    shot = choose_ai_shot(
        game["strategy"],
        game["enemy_knowledge"],
        game["target_queue"],
        game["remaining_ai_ships"],
    )

    if shot is None:
        # This should only happen if there are no untried cells left.
        game["winner"] = "player"
        return

    row, column = shot
    result = fire_shot(
        game["player_board"],
        game["enemy_knowledge"],
        row,
        column,
    )

    if result == "already":
        # Safety fallback: choose an untried random cell.
        shot = random_choose_shot(game["enemy_knowledge"])
        if shot is None:
            game["winner"] = "player"
            return
        row, column = shot
        result = fire_shot(
            game["player_board"],
            game["enemy_knowledge"],
            row,
            column,
        )

    game["ai_shots"] += 1

    if result == "hit":
        sunk_ship = find_sunk_ship(game["player_fleet"], game["player_board"], row, column)

        if sunk_ship is not None:
            game["message"] = f"The AI sank your {sunk_ship['name']}!"
            game["message_colour"] = RED

            # Remove one copy of this ship length from the AI's remaining fleet list.
            if sunk_ship["length"] in game["remaining_ai_ships"]:
                game["remaining_ai_ships"].remove(sunk_ship["length"])

            # Clear old targets when a ship has been sunk.
            game["target_queue"].clear()
        else:
            game["message"] = "The AI scored a hit on your fleet!"
            game["message_colour"] = RED

            if game["strategy"] == "Medium":
                add_adjacent_targets(
                    game["enemy_knowledge"],
                    game["target_queue"],
                    row,
                    column,
                )
    else:
        game["message"] = "The AI missed. Your turn."
        game["message_colour"] = MISS_COLOUR

    # Check whether the AI has won.
    if all_ships_sunk(game["player_fleet"]):
        game["winner"] = "ai"
        return

    # No bonus turn for a hit: the player acts next.
    game["turn"] = "player"


# Main Loop

def main():
    state = "menu"
    game = None
    running = True

    while running:
        
        # Process events
        
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
                if state in ["playing", "game_over"]:
                    state = "menu"
                    game = None

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if state == "menu":
                    for strategy in AI_STRATEGIES:
                        if MENU_BUTTONS[strategy].collidepoint(event.pos):
                            game = start_game(strategy)
                            state = "playing"
                            break

                elif state == "playing" and game is not None:
                    if IN_GAME_MENU_BUTTON.collidepoint(event.pos):
                        state = "menu"
                        game = None
                    elif game["turn"] == "player":
                        selected_cell = get_board_cell(event.pos, ENEMY_X, BOARD_Y)

                        if selected_cell is not None:
                            row, column = selected_cell
                            player_fire(game, row, column)

                        if game["winner"] is not None:
                            state = "game_over"

                elif state == "game_over" and game is not None:
                    if REPLAY_BUTTON.collidepoint(event.pos):
                        game = start_game(game["strategy"])
                        state = "playing"
                    elif GAMEOVER_MENU_BUTTON.collidepoint(event.pos):
                        state = "menu"
                        game = None


        # Update game state
        
        if state == "playing" and game is not None:
            if game["turn"] == "ai" and pygame.time.get_ticks() >= game["ai_move_at"]:
                ai_take_turn(game)

                if game["winner"] is not None:
                    state = "game_over"

        # Draw current screen
        
        if state == "menu":
            draw_menu()

        elif state == "playing" and game is not None:
            draw_game(game)

        elif state == "game_over" and game is not None:
            draw_game(game)
            draw_game_over(game)

        pygame.display.flip()
        clock.tick(60)

    pygame.quit()


# Only run the game when this file is executed directly.
if __name__ == "__main__":
    main()
