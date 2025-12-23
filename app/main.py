import sys
import chess
import chess.svg

from PySide6 import QtCore, QtGui, QtWidgets
from PySide6.QtSvg import QSvgRenderer

from engine import SimpleEngine, EngineConfig

LIGHT = "#eeeed2"
DARK  = "#769656"
PANEL = "#2b2a28"
BG    = "#1f1e1c"
TEXT  = "#e6e6e6"
ACCENT= "#7fa650"

def piece_name_ru(piece: chess.Piece) -> str:
    if piece.piece_type == chess.PAWN: return "пешку"
    if piece.piece_type == chess.KNIGHT: return "коня"
    if piece.piece_type == chess.BISHOP: return "слона"
    if piece.piece_type == chess.ROOK: return "ладью"
    if piece.piece_type == chess.QUEEN: return "ферзя"
    if piece.piece_type == chess.KING: return "короля"
    return "фигуру"

def svg_to_pixmap(svg: str, size: int) -> QtGui.QPixmap:
    renderer = QSvgRenderer(QtCore.QByteArray(svg.encode("utf-8")))
    image = QtGui.QImage(size, size, QtGui.QImage.Format_ARGB32)
    image.fill(QtCore.Qt.transparent)
    painter = QtGui.QPainter(image)
    renderer.render(painter)
    painter.end()
    return QtGui.QPixmap.fromImage(image)

class BoardWidget(QtWidgets.QWidget):
    move_made = QtCore.Signal(chess.Move)  # emitted when user makes a legal move

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("BoardWidget")

        self.square_size = 72
        self.flip = False  # False: White bottom
        self.buttons: dict[chess.Square, QtWidgets.QToolButton] = {}
        self._icon_cache: dict[tuple[str,int], QtGui.QIcon] = {}

        grid = QtWidgets.QGridLayout(self)
        grid.setSpacing(0)
        grid.setContentsMargins(0,0,0,0)

        for r in range(8):
            for c in range(8):
                btn = QtWidgets.QToolButton(self)
                btn.setAutoRaise(True)
                btn.setCursor(QtCore.Qt.PointingHandCursor)
                btn.setFixedSize(self.square_size, self.square_size)
                btn.setIconSize(QtCore.QSize(int(self.square_size*0.88), int(self.square_size*0.88)))
                btn.clicked.connect(self._make_click_handler(r, c))
                grid.addWidget(btn, r, c)
        self.grid = grid

        self.board = chess.Board()
        self.selected: chess.Square | None = None
        self.legal_targets: set[chess.Square] = set()
        self.last_move: chess.Move | None = None

        self._render_all()

    def set_board(self, board: chess.Board):
        self.board = board
        self.selected = None
        self.legal_targets = set()
        self.last_move = board.peek() if board.move_stack else None
        self._render_all()

    def set_flip(self, flip: bool):
        self.flip = flip
        self._render_all()

    def _make_click_handler(self, r: int, c: int):
        def handler():
            sq = self._display_to_square(r, c)
            self._on_square_clicked(sq)
        return handler

    def _display_to_square(self, r: int, c: int) -> chess.Square:
        if not self.flip:
            file_ = c
            rank_ = 7 - r
        else:
            file_ = 7 - c
            rank_ = r
        return chess.square(file_, rank_)

    def _square_to_display(self, sq: chess.Square) -> tuple[int,int]:
        file_ = chess.square_file(sq)
        rank_ = chess.square_rank(sq)
        if not self.flip:
            r = 7 - rank_
            c = file_
        else:
            r = rank_
            c = 7 - file_
        return r, c

    def _icon_for_piece(self, piece: chess.Piece, size: int) -> QtGui.QIcon:
        key = (piece.symbol(), size)
        if key in self._icon_cache:
            return self._icon_cache[key]
        svg = chess.svg.piece(piece, size=size)
        px = svg_to_pixmap(svg, size)
        icon = QtGui.QIcon(px)
        self._icon_cache[key] = icon
        return icon

    def _legal_targets_from(self, from_sq: chess.Square) -> set[chess.Square]:
        targets = set()
        for m in self.board.legal_moves:
            if m.from_square == from_sq:
                targets.add(m.to_square)
        return targets

    def _on_square_clicked(self, sq: chess.Square):
        piece = self.board.piece_at(sq)

        if self.selected is None:
            # select own piece
            if piece and piece.color == self.board.turn:
                self.selected = sq
                self.legal_targets = self._legal_targets_from(sq)
                self._render_all()
            return

        # if clicked same square -> unselect
        if sq == self.selected:
            self.selected = None
            self.legal_targets = set()
            self._render_all()
            return

        # if clicked another own piece -> change selection
        if piece and piece.color == self.board.turn:
            self.selected = sq
            self.legal_targets = self._legal_targets_from(sq)
            self._render_all()
            return

        # try move
        if sq in self.legal_targets:
            move = chess.Move(self.selected, sq)
            # handle promotions
            if self._is_promotion_move(move):
                promo = self._ask_promotion()
                if promo is None:
                    return
                move = chess.Move(self.selected, sq, promotion=promo)

            if move in self.board.legal_moves:
                self.move_made.emit(move)

        # reset selection after attempt
        self.selected = None
        self.legal_targets = set()
        self._render_all()

    def _is_promotion_move(self, move: chess.Move) -> bool:
        piece = self.board.piece_at(move.from_square)
        if not piece or piece.piece_type != chess.PAWN:
            return False
        rank_to = chess.square_rank(move.to_square)
        return (piece.color == chess.WHITE and rank_to == 7) or (piece.color == chess.BLACK and rank_to == 0)

    def _ask_promotion(self) -> int | None:
        items = [("Ферзь (Q)", chess.QUEEN), ("Ладья (R)", chess.ROOK), ("Слон (B)", chess.BISHOP), ("Конь (N)", chess.KNIGHT)]
        dlg = QtWidgets.QInputDialog(self)
        dlg.setWindowTitle("Промоушен")
        dlg.setLabelText("Выбери фигуру:")
        dlg.setComboBoxItems([t for t,_ in items])
        dlg.setTextValue(items[0][0])
        ok = dlg.exec()
        if not ok:
            return None
        txt = dlg.textValue()
        for t, v in items:
            if t == txt:
                return v
        return chess.QUEEN

    def _render_all(self):
        # paint each display cell
        for r in range(8):
            for c in range(8):
                sq = self._display_to_square(r, c)
                btn = self.grid.itemAtPosition(r, c).widget()

                base = LIGHT if ((r + c) % 2 == 0) else DARK
                style = f"background-color: {base}; border: 0px;"
                # last move highlight
                if self.last_move and (sq == self.last_move.from_square or sq == self.last_move.to_square):
                    style = f"background-color: #f6f669; border: 0px;"
                # legal targets highlight
                if sq in self.legal_targets:
                    style = f"background-color: #baca44; border: 0px;"
                # selected highlight
                if self.selected == sq:
                    style = f"background-color: #f6f669; border: 3px solid #d3b84c;"
                # check highlight (king in check)
                if self.board.is_check():
                    king_sq = self.board.king(self.board.turn)
                    if king_sq is not None and sq == king_sq:
                        style = f"background-color: #e05d5d; border: 3px solid #b73c3c;"

                btn.setStyleSheet(style)

                piece = self.board.piece_at(sq)
                if piece:
                    icon_size = int(self.square_size * 0.88)
                    btn.setIcon(self._icon_for_piece(piece, icon_size))
                else:
                    btn.setIcon(QtGui.QIcon())

class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("ChessGame — vs ChatGPT")
        self.setMinimumSize(980, 680)

        self.human_color = chess.WHITE
        self.engine_color = chess.BLACK
        self.engine = SimpleEngine(self.engine_color, EngineConfig(depth=3, randomness=0.12))

        self.board = chess.Board()

        root = QtWidgets.QWidget()
        root.setStyleSheet(f"background-color: {BG}; color: {TEXT};")
        self.setCentralWidget(root)

        layout = QtWidgets.QHBoxLayout(root)
        layout.setContentsMargins(18, 18, 18, 18)
        layout.setSpacing(18)

        # left: board
        self.board_widget = BoardWidget()
        self.board_widget.set_board(self.board)
        self.board_widget.move_made.connect(self.on_human_move)

        board_card = QtWidgets.QFrame()
        board_card.setStyleSheet(f"background-color: {PANEL}; border-radius: 14px;")
        board_layout = QtWidgets.QVBoxLayout(board_card)
        board_layout.setContentsMargins(14, 14, 14, 14)
        board_layout.addWidget(self.board_widget, alignment=QtCore.Qt.AlignCenter)

        layout.addWidget(board_card, stretch=0)

        # right: panels
        right = QtWidgets.QFrame()
        right.setStyleSheet(f"background-color: {PANEL}; border-radius: 14px;")
        right_layout = QtWidgets.QVBoxLayout(right)
        right_layout.setContentsMargins(14, 14, 14, 14)
        right_layout.setSpacing(12)

        # controls
        controls = QtWidgets.QHBoxLayout()
        self.btn_new = self._mk_btn("New Game", self.new_game)
        self.btn_undo = self._mk_btn("Undo", self.undo_turn)
        self.btn_flip = self._mk_btn("Flip", self.flip_board)
        self.btn_swap = self._mk_btn("Swap sides", self.swap_sides)
        controls.addWidget(self.btn_new)
        controls.addWidget(self.btn_undo)
        controls.addWidget(self.btn_flip)
        controls.addWidget(self.btn_swap)
        right_layout.addLayout(controls)

        # status
        self.status_lbl = QtWidgets.QLabel("")
        self.status_lbl.setStyleSheet("font-size: 14px; padding: 6px 2px;")
        right_layout.addWidget(self.status_lbl)

        # move list
        self.moves = QtWidgets.QListWidget()
        self.moves.setStyleSheet(
            "background-color: #1b1a18; border: 1px solid #3a3835; border-radius: 10px; padding: 6px;"
        )
        self.moves.setMinimumHeight(220)
        right_layout.addWidget(QtWidgets.QLabel("Moves"))
        right_layout.addWidget(self.moves)

        # chat
        right_layout.addWidget(QtWidgets.QLabel("ChatGPT (opponent)"))
        self.chat = QtWidgets.QTextEdit()
        self.chat.setReadOnly(True)
        self.chat.setStyleSheet(
            "background-color: #1b1a18; border: 1px solid #3a3835; border-radius: 10px; padding: 8px;"
        )
        self.chat.setMinimumHeight(260)
        right_layout.addWidget(self.chat, stretch=1)

        layout.addWidget(right, stretch=1)

        self._sync_ui(full=True)

        # if engine is White initially
        QtCore.QTimer.singleShot(80, self.engine_step)

    def _mk_btn(self, text: str, slot):
        b = QtWidgets.QPushButton(text)
        b.clicked.connect(slot)
        b.setStyleSheet(
            f"QPushButton {{ background-color: {ACCENT}; color: #101010; border: 0px; border-radius: 10px; padding: 10px 12px; font-weight: 600; }}"
            f"QPushButton:hover {{ background-color: #8bbf5a; }}"
            f"QPushButton:pressed {{ background-color: #6a8f3f; }}"
        )
        return b

    def new_game(self):
        self.board = chess.Board()
        self.board_widget.set_board(self.board)
        self.moves.clear()
        self.chat.clear()
        self._append_chat("ChatGPT", "Новая партия. Я готов.")
        self._sync_ui(full=True)
        QtCore.QTimer.singleShot(80, self.engine_step)

    def undo_turn(self):
        # pop until it's human to move (undo "full turn")
        if not self.board.move_stack:
            return
        while self.board.move_stack and self.board.turn != self.human_color:
            self.board.pop()
        if self.board.move_stack:
            self.board.pop()
        self.board_widget.set_board(self.board)
        self._rebuild_moves_list()
        self._sync_ui(full=True)

    def flip_board(self):
        self.board_widget.set_flip(not self.board_widget.flip)

    def swap_sides(self):
        self.human_color = not self.human_color
        self.engine_color = not self.engine_color
        self.engine = SimpleEngine(self.engine_color, EngineConfig(depth=3, randomness=0.12))
        self._append_chat("System", f"Ты играешь за {'Белых' if self.human_color else 'Чёрных'}.")
        self._sync_ui(full=True)
        QtCore.QTimer.singleShot(80, self.engine_step)

    def on_human_move(self, move: chess.Move):
        if self.board.is_game_over():
            return
        if self.board.turn != self.human_color:
            return
        if move not in self.board.legal_moves:
            return

        san = self.board.san(move)
        self.board.push(move)
        self.board_widget.set_board(self.board)
        self._add_move_to_list(san)
        self._sync_ui()
        QtCore.QTimer.singleShot(80, self.engine_step)

    def engine_step(self):
        if self.board.is_game_over():
            self._sync_ui(full=True)
            return
        if self.board.turn != self.engine_color:
            self._sync_ui()
            return

        before = self.board.copy(stack=True)
        move = self.engine.choose_move(self.board)
        if move is None:
            self._sync_ui(full=True)
            return

        san = self.board.san(move)

        # Build ChatGPT-style message (offline, template-based)
        msg = self._explain_move(before, move, san)

        self.board.push(move)
        self.board_widget.set_board(self.board)
        self._add_move_to_list(san)
        self._append_chat("ChatGPT", msg)
        self._sync_ui(full=True)

    def _explain_move(self, before: chess.Board, move: chess.Move, san: str) -> str:
        parts = [f"Мой ход: {san}."]
        if before.is_capture(move):
            captured = before.piece_at(move.to_square)
            if captured:
                parts.append(f"Забираю {piece_name_ru(captured)} и упрощаю позицию.")
            else:
                parts.append("Делаю размен.")
        if before.gives_check(move):
            parts.append("Даю шах, чтобы ограничить варианты ответа.")
        if san in ("O-O", "O-O-O"):
            parts.append("Рокировка — король в безопасности, ладья включается в игру.")

        moved = before.piece_at(move.from_square)
        if moved:
            # small heuristics
            center = {chess.E4, chess.D4, chess.E5, chess.D5}
            if move.to_square in center:
                parts.append("Захватываю/контролирую центр.")
            if moved.piece_type in (chess.KNIGHT, chess.BISHOP) and chess.square_rank(move.from_square) in (0, 7):
                parts.append("Развиваю фигуру для активности.")

        # threat hint: after move, does it attack something?
        after = before.copy(stack=False)
        after.push(move)
        attackers = after.attackers(self.engine_color, move.to_square)
        # mention one attacked enemy piece if exists
        attacked_piece_sq = None
        for sq in chess.SQUARES:
            p = after.piece_at(sq)
            if p and p.color != self.engine_color and after.is_attacked_by(self.engine_color, sq):
                attacked_piece_sq = sq
                break
        if attacked_piece_sq is not None:
            p = after.piece_at(attacked_piece_sq)
            if p:
                parts.append(f"Параллельно создаю давление на {piece_name_ru(p)}.")

        return " ".join(parts)

    def _append_chat(self, who: str, text: str):
        self.chat.append(f"<b>{who}:</b> {QtGui.QTextDocument().toPlainText() if False else text}")

    def _add_move_to_list(self, san: str):
        # Display like chess.com-ish: "1. e4", "… e5"
        ply = self.board.ply()
        # ply after push -> if ply is even => black just moved; if odd => white just moved
        if ply % 2 == 1:
            move_no = (ply + 1) // 2
            self.moves.addItem(f"{move_no}. {san}")
        else:
            self.moves.addItem(f"… {san}")
        self.moves.scrollToBottom()

    def _rebuild_moves_list(self):
        self.moves.clear()
        b = chess.Board()
        for mv in self.board.move_stack:
            san = b.san(mv)
            b.push(mv)
            ply = b.ply()
            if ply % 2 == 1:
                move_no = (ply + 1) // 2
                self.moves.addItem(f"{move_no}. {san}")
            else:
                self.moves.addItem(f"… {san}")
        self.moves.scrollToBottom()

    def _sync_ui(self, full: bool=False):
        # status text
        if self.board.is_checkmate():
            winner = "Белые" if self.board.turn == chess.BLACK else "Чёрные"
            self.status_lbl.setText(f"Checkmate. Победили: {winner}.")
            return
        if self.board.is_stalemate():
            self.status_lbl.setText("Stalemate. Ничья.")
            return
        if self.board.is_insufficient_material():
            self.status_lbl.setText("Insufficient material. Ничья.")
            return

        side = "Белые" if self.board.turn == chess.WHITE else "Чёрные"
        who = "твой ход" if self.board.turn == self.human_color else "ход ChatGPT"
        check = " (шах)" if self.board.is_check() else ""
        self.status_lbl.setText(f"{side} ходят — {who}{check}.")

def main():
    app = QtWidgets.QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
