"""
Graphical Chess Game (pygame-ce)
----------------------------------
Click-to-move chess with a rendered board, legal-move highlighting,
check/checkmate detection, and an optional random-move bot opponent.
 
Requires:
    pip install pygame-ce chess
 
    (pygame-ce is the actively maintained "Community Edition" fork of
    pygame. It's a drop-in replacement - it still installs and imports
    as the "pygame" module - and it's the version to use if plain
    "pygame" fails to build on your Python version, e.g. Python 3.14+.)
 
Run:
    python chess_gui.py
 
Controls:
    - Click a piece to select it (legal destination squares light up)
    - Click a highlighted square to move there
    - Click the same piece again (or right-click) to deselect
    - Pawn promotion: a small menu appears - click Q / R / B / N
    - Press 'r' to restart, 'u' to undo a move
"""
 
import sys
import random
 
try:
    import pygame
except ImportError as exc:
    raise ImportError(
        "Could not import pygame. Install pygame-ce (recommended) with:\n"
        "    pip install pygame-ce\n"
        "or, on Python versions where it builds fine, plain pygame:\n"
        "    pip install pygame"
    ) from exc
 
import chess
 
# ---------------------------------------------------------------- settings
BOARD_SIZE = 640
SQUARE = BOARD_SIZE // 8
PANEL_HEIGHT = 60
WINDOW_W, WINDOW_H = BOARD_SIZE, BOARD_SIZE + PANEL_HEIGHT
 
LIGHT = (240, 217, 181)
DARK = (181, 136, 99)
HIGHLIGHT = (246, 246, 105)
MOVE_DOT = (100, 100, 100)
SELECT_BORDER = (50, 150, 50)
CHECK_COLOR = (220, 80, 80)
PANEL_BG = (30, 30, 30)
PANEL_TEXT = (230, 230, 230)
 
PLAY_VS_BOT = True       # set False for two-player hotseat
BOT_PLAYS = chess.BLACK  # which color the bot controls
 
# Fonts that are known to include the chess-piece Unicode glyphs (U+2654-265F),
# checked in order across platforms: Segoe UI Symbol (Windows), DejaVu Sans
# (Linux), Arial Unicode MS / Apple Symbols (macOS), plus a couple of common
# open fonts some systems have installed.
CHESS_GLYPH_FONT_CANDIDATES = [
    "segoeuisymbol", "seguisym",       # Windows
    "dejavusans",                       # Linux
    "arialunicodems", "applesymbols",   # macOS
    "notosanssymbols2", "symbola", "freeserif",
]
 
PIECE_UNICODE = {
    "P": "♙", "N": "♘", "B": "♗", "R": "♖", "Q": "♕", "K": "♔",
    "p": "♟", "n": "♞", "b": "♝", "r": "♜", "q": "♛", "k": "♚",
}
 
# Fallback if no font on the system has the chess glyphs: draw plain letters
# instead (uppercase = white, lowercase = black), on a colored disc.
PIECE_LETTER = {
    "P": "P", "N": "N", "B": "B", "R": "R", "Q": "Q", "K": "K",
    "p": "p", "n": "n", "b": "b", "r": "r", "q": "q", "k": "k",
}
 
 
def find_chess_glyph_font():
    """Return a filesystem path to a font that can render chess Unicode
    glyphs, or None if none of the known candidates are installed."""
    for name in CHESS_GLYPH_FONT_CANDIDATES:
        path = pygame.font.match_font(name)
        if path:
            return path
    return None
 
 
def square_to_xy(square: chess.Square, flipped: bool = False):
    """Convert a chess square (0-63) to top-left pixel coords on screen."""
    file = chess.square_file(square)
    rank = chess.square_rank(square)
    if flipped:
        file = 7 - file
        rank = 7 - rank
    x = file * SQUARE
    y = (7 - rank) * SQUARE
    return x, y
 
 
def xy_to_square(x: int, y: int, flipped: bool = False) -> chess.Square:
    file = x // SQUARE
    rank = 7 - (y // SQUARE)
    if flipped:
        file = 7 - file
        rank = 7 - rank
    return chess.square(file, rank)
 
 
class ChessGUI:
    def __init__(self):
        pygame.init()
        pygame.display.set_caption("Python Chess")
        self.screen = pygame.display.set_mode((WINDOW_W, WINDOW_H))
        self.clock = pygame.time.Clock()
 
        glyph_font_path = find_chess_glyph_font()
        self.use_letter_fallback = glyph_font_path is None
        if self.use_letter_fallback:
            print(
                "Warning: no font with chess Unicode glyphs was found on this "
                "system. Falling back to lettered pieces (K/Q/R/B/N/P)."
            )
 
        self.piece_font = pygame.font.Font(glyph_font_path, int(SQUARE * 0.65))
        self.ui_font = pygame.font.Font(None, 26)
        self.promo_font = pygame.font.Font(glyph_font_path, 40)
 
        self.board = chess.Board()
        self.selected_square = None
        self.legal_targets = []
        self.pending_promotion = None  # (from_sq, to_sq) awaiting piece choice
        self.status_message = ""
 
        self.coord_font = pygame.font.Font(None, 16)
 
    def is_flipped(self) -> bool:
        """In two-player hotseat mode, flip the board each turn so the
        player whose turn it is always sees their own pieces at the
        bottom. When playing vs the bot, the human's color stays fixed
        at the bottom (no flipping needed)."""
        if PLAY_VS_BOT:
            return False
        return self.board.turn == chess.BLACK
 
    # ------------------------------------------------------------ drawing
    def draw_board(self):
        flipped = self.is_flipped()
 
        for rank in range(8):
            for file in range(8):
                square = chess.square(file, rank)
                x, y = square_to_xy(square, flipped)
                color = LIGHT if (file + rank) % 2 == 0 else DARK
                pygame.draw.rect(self.screen, color, (x, y, SQUARE, SQUARE))
 
        # small coordinate labels along the left edge (ranks) and bottom edge (files)
        files = "abcdefgh"
        for i in range(8):
            file_index = 7 - i if flipped else i
            rank_index = i if flipped else 7 - i
 
            # file letters along the bottom row
            fx, fy = i * SQUARE, BOARD_SIZE - SQUARE
            label = self.coord_font.render(files[file_index], True, (0, 0, 0))
            self.screen.blit(label, (fx + SQUARE - label.get_width() - 3,
                                      fy + SQUARE - label.get_height() - 2))
 
            # rank numbers along the left column
            rx, ry = 0, i * SQUARE
            label = self.coord_font.render(str(rank_index + 1), True, (0, 0, 0))
            self.screen.blit(label, (rx + 3, ry + 2))
 
        # highlight king in check
        if self.board.is_check():
            king_sq = self.board.king(self.board.turn)
            x, y = square_to_xy(king_sq, flipped)
            pygame.draw.rect(self.screen, CHECK_COLOR, (x, y, SQUARE, SQUARE), 6)
 
        # highlight selected square
        if self.selected_square is not None:
            x, y = square_to_xy(self.selected_square, flipped)
            pygame.draw.rect(self.screen, SELECT_BORDER, (x, y, SQUARE, SQUARE), 5)
 
        # highlight legal destination squares
        for move in self.legal_targets:
            x, y = square_to_xy(move.to_square, flipped)
            center = (x + SQUARE // 2, y + SQUARE // 2)
            if self.board.piece_at(move.to_square):
                pygame.draw.circle(self.screen, HIGHLIGHT, center, SQUARE // 2, 5)
            else:
                pygame.draw.circle(self.screen, MOVE_DOT, center, SQUARE // 8)
 
    def piece_glyph(self, symbol: str) -> str:
        """Return the character to draw for a piece symbol (e.g. 'K', 'p'),
        using the Unicode chess glyph if available, else a plain letter."""
        return PIECE_LETTER[symbol] if self.use_letter_fallback else PIECE_UNICODE[symbol]
 
    def draw_pieces(self):
        flipped = self.is_flipped()
        for square in chess.SQUARES:
            piece = self.board.piece_at(square)
            if not piece:
                continue
            x, y = square_to_xy(square, flipped)
            cx, cy = x + SQUARE // 2, y + SQUARE // 2
            symbol = self.piece_glyph(piece.symbol())
            fill = (255, 255, 255) if piece.color == chess.WHITE else (20, 20, 20)
 
            if self.use_letter_fallback:
                # draw a colored disc behind the letter so both colors read clearly
                disc_color = (70, 70, 70) if piece.color == chess.WHITE else (230, 230, 230)
                pygame.draw.circle(self.screen, disc_color, (cx, cy), int(SQUARE * 0.4))
                text = self.piece_font.render(symbol, True, fill)
                self.screen.blit(text, text.get_rect(center=(cx, cy)))
            else:
                outline = self.piece_font.render(symbol, True, (0, 0, 0))
                text = self.piece_font.render(symbol, True, fill)
                rect = text.get_rect(center=(cx, cy))
                if piece.color == chess.WHITE:
                    # draw a thin dark outline behind white pieces for visibility
                    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                        self.screen.blit(outline, outline.get_rect(
                            center=(rect.centerx + dx, rect.centery + dy)))
                self.screen.blit(text, rect)
 
    def draw_panel(self):
        pygame.draw.rect(self.screen, PANEL_BG, (0, BOARD_SIZE, WINDOW_W, PANEL_HEIGHT))
        turn_text = "White to move" if self.board.turn == chess.WHITE else "Black to move"
        msg = self.status_message or turn_text
        text = self.ui_font.render(msg, True, PANEL_TEXT)
        self.screen.blit(text, (10, BOARD_SIZE + PANEL_HEIGHT // 2 - text.get_height() // 2))
 
        hint = self.ui_font.render("R: restart   U: undo", True, (150, 150, 150))
        self.screen.blit(hint, (WINDOW_W - hint.get_width() - 10,
                                 BOARD_SIZE + PANEL_HEIGHT // 2 - hint.get_height() // 2))
 
    def draw_promotion_menu(self):
        if not self.pending_promotion:
            return
        from_sq, to_sq = self.pending_promotion
        color = self.board.piece_at(from_sq).color
        pieces = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
        symbols = {chess.QUEEN: "Q", chess.ROOK: "R", chess.BISHOP: "B", chess.KNIGHT: "N"}
        box_w = SQUARE * 4
        box_h = SQUARE
        box_x = (WINDOW_W - box_w) // 2
        box_y = (BOARD_SIZE - box_h) // 2
        pygame.draw.rect(self.screen, (250, 250, 250), (box_x, box_y, box_w, box_h))
        pygame.draw.rect(self.screen, (0, 0, 0), (box_x, box_y, box_w, box_h), 3)
        for i, pt in enumerate(pieces):
            cx = box_x + i * SQUARE + SQUARE // 2
            cy = box_y + SQUARE // 2
            letter = symbols[pt].lower() if color == chess.BLACK else symbols[pt]
            glyph = self.piece_glyph(letter)
            text = self.promo_font.render(glyph, True, (0, 0, 0))
            self.screen.blit(text, text.get_rect(center=(cx, cy)))
 
    # ------------------------------------------------------------- logic
    def status_after_move(self):
        if self.board.is_checkmate():
            winner = "Black" if self.board.turn == chess.WHITE else "White"
            self.status_message = f"Checkmate — {winner} wins! (R to restart)"
        elif self.board.is_stalemate():
            self.status_message = "Draw by stalemate. (R to restart)"
        elif self.board.is_insufficient_material():
            self.status_message = "Draw — insufficient material. (R to restart)"
        elif self.board.is_check():
            self.status_message = "Check!"
        else:
            self.status_message = ""
 
    def try_select_or_move(self, square: chess.Square):
        if self.board.is_game_over():
            return
 
        # if a piece is already selected, check if this click is a legal move
        if self.selected_square is not None:
            move = chess.Move(self.selected_square, square)
            piece = self.board.piece_at(self.selected_square)
 
            # handle promotion: if pawn reaching last rank, open menu instead
            if piece and piece.piece_type == chess.PAWN and \
               chess.square_rank(square) in (0, 7) and \
               chess.Move(self.selected_square, square, promotion=chess.QUEEN) in self.board.legal_moves:
                self.pending_promotion = (self.selected_square, square)
                self.selected_square = None
                self.legal_targets = []
                return
 
            if move in self.board.legal_moves:
                self.board.push(move)
                self.selected_square = None
                self.legal_targets = []
                self.status_after_move()
                self.maybe_bot_move()
                return
 
        # otherwise, try to select a piece
        piece = self.board.piece_at(square)
        if piece and piece.color == self.board.turn:
            self.selected_square = square
            self.legal_targets = [m for m in self.board.legal_moves if m.from_square == square]
        else:
            self.selected_square = None
            self.legal_targets = []
 
    def finish_promotion(self, piece_type: int):
        from_sq, to_sq = self.pending_promotion
        move = chess.Move(from_sq, to_sq, promotion=piece_type)
        if move in self.board.legal_moves:
            self.board.push(move)
            self.status_after_move()
        self.pending_promotion = None
        self.maybe_bot_move()
 
    def maybe_bot_move(self):
        if PLAY_VS_BOT and not self.board.is_game_over() and self.board.turn == BOT_PLAYS:
            move = random.choice(list(self.board.legal_moves))
            self.board.push(move)
            self.status_after_move()
 
    def handle_promotion_click(self, pos):
        box_w = SQUARE * 4
        box_x = (WINDOW_W - box_w) // 2
        box_y = (BOARD_SIZE - SQUARE) // 2
        x, y = pos
        if box_y <= y <= box_y + SQUARE and box_x <= x <= box_x + box_w:
            idx = (x - box_x) // SQUARE
            pieces = [chess.QUEEN, chess.ROOK, chess.BISHOP, chess.KNIGHT]
            if 0 <= idx < 4:
                self.finish_promotion(pieces[idx])
 
    def restart(self):
        self.board.reset()
        self.selected_square = None
        self.legal_targets = []
        self.pending_promotion = None
        self.status_message = ""
 
    def undo(self):
        if self.pending_promotion:
            return
        if self.board.move_stack:
            self.board.pop()
            # if playing vs bot, undo the bot's move too so it's human's turn again
            if PLAY_VS_BOT and self.board.move_stack and self.board.turn != BOT_PLAYS:
                self.board.pop()
        self.selected_square = None
        self.legal_targets = []
        self.status_message = ""
 
    # --------------------------------------------------------------- run
    def run(self):
        running = True
        while running:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    running = False
 
                elif event.type == pygame.KEYDOWN:
                    if event.key == pygame.K_r:
                        self.restart()
                    elif event.key == pygame.K_u:
                        self.undo()
 
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                    x, y = event.pos
                    if y >= BOARD_SIZE:
                        continue
                    if self.pending_promotion:
                        self.handle_promotion_click(event.pos)
                    else:
                        square = xy_to_square(x, y, self.is_flipped())
                        self.try_select_or_move(square)
 
                elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 3:
                    self.selected_square = None
                    self.legal_targets = []
 
            self.screen.fill((0, 0, 0))
            self.draw_board()
            self.draw_pieces()
            self.draw_panel()
            self.draw_promotion_menu()
            pygame.display.flip()
            self.clock.tick(60)
 
        pygame.quit()
        sys.exit()


if __name__ == "__main__":
    # set number of players
    player_count = int(input("Number of players (1 or 2): "))
    if player_count == 2:
        PLAY_VS_BOT = False
    
    ChessGUI().run()