import math
import random
from dataclasses import dataclass
import chess

PIECE_VALUE = {
    chess.PAWN: 100,
    chess.KNIGHT: 320,
    chess.BISHOP: 330,
    chess.ROOK: 500,
    chess.QUEEN: 900,
    chess.KING: 0,
}

# Piece-square tables (white perspective). Values are modest: enough to play decently.
PST = {
    chess.PAWN: [
         0,  0,  0,  0,  0,  0,  0,  0,
        50, 50, 50, 55, 55, 50, 50, 50,
        10, 10, 20, 30, 30, 20, 10, 10,
         5,  5, 10, 25, 25, 10,  5,  5,
         0,  0,  0, 20, 20,  0,  0,  0,
         5, -5,-10,  0,  0,-10, -5,  5,
         5, 10, 10,-20,-20, 10, 10,  5,
         0,  0,  0,  0,  0,  0,  0,  0,
    ],
    chess.KNIGHT: [
        -50,-40,-30,-30,-30,-30,-40,-50,
        -40,-20,  0,  0,  0,  0,-20,-40,
        -30,  0, 10, 15, 15, 10,  0,-30,
        -30,  5, 15, 20, 20, 15,  5,-30,
        -30,  0, 15, 20, 20, 15,  0,-30,
        -30,  5, 10, 15, 15, 10,  5,-30,
        -40,-20,  0,  5,  5,  0,-20,-40,
        -50,-40,-30,-30,-30,-30,-40,-50,
    ],
    chess.BISHOP: [
        -20,-10,-10,-10,-10,-10,-10,-20,
        -10,  0,  0,  0,  0,  0,  0,-10,
        -10,  0,  5, 10, 10,  5,  0,-10,
        -10,  5,  5, 10, 10,  5,  5,-10,
        -10,  0, 10, 10, 10, 10,  0,-10,
        -10, 10, 10, 10, 10, 10, 10,-10,
        -10,  5,  0,  0,  0,  0,  5,-10,
        -20,-10,-10,-10,-10,-10,-10,-20,
    ],
    chess.ROOK: [
         0,  0,  0,  5,  5,  0,  0,  0,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
        -5,  0,  0,  0,  0,  0,  0, -5,
         5, 10, 10, 10, 10, 10, 10,  5,
         0,  0,  0,  0,  0,  0,  0,  0,
    ],
    chess.QUEEN: [
        -20,-10,-10, -5, -5,-10,-10,-20,
        -10,  0,  0,  0,  0,  0,  0,-10,
        -10,  0,  5,  5,  5,  5,  0,-10,
         -5,  0,  5,  5,  5,  5,  0, -5,
          0,  0,  5,  5,  5,  5,  0, -5,
        -10,  5,  5,  5,  5,  5,  0,-10,
        -10,  0,  5,  0,  0,  0,  0,-10,
        -20,-10,-10, -5, -5,-10,-10,-20,
    ],
    chess.KING: [
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -30,-40,-40,-50,-50,-40,-40,-30,
        -20,-30,-30,-40,-40,-30,-30,-20,
        -10,-20,-20,-20,-20,-20,-20,-10,
         20, 20,  0,  0,  0,  0, 20, 20,
         20, 30, 10,  0,  0, 10, 30, 20,
    ],
}

def pst_value(piece_type: int, color: bool, square: chess.Square) -> int:
    table = PST.get(piece_type)
    if not table:
        return 0
    idx = square if color == chess.WHITE else chess.square_mirror(square)
    return table[idx]

@dataclass
class EngineConfig:
    depth: int = 3
    randomness: float = 0.12  # slight variety among best moves

class SimpleEngine:
    """
    Local chess engine (alpha-beta). Uses evaluation from White perspective:
    positive -> White better, negative -> Black better.
    """
    def __init__(self, color: bool, config: EngineConfig | None = None):
        self.color = color
        self.config = config or EngineConfig()

    def choose_move(self, board: chess.Board) -> chess.Move | None:
        if board.is_game_over() or board.turn != self.color:
            return None

        moves = list(board.legal_moves)
        if not moves:
            return None

        # Move ordering: checks, captures, promotions first
        def order_key(m: chess.Move) -> int:
            score = 0
            if board.gives_check(m):
                score += 3000
            if board.is_capture(m):
                score += 2000
            if m.promotion:
                score += 1500
            # prefer central moves a bit
            to_sq = m.to_square
            file = chess.square_file(to_sq)
            rank = chess.square_rank(to_sq)
            if 2 <= file <= 5 and 2 <= rank <= 5:
                score += 50
            return -score

        moves.sort(key=order_key)

        best_moves: list[chess.Move] = []
        best_score = None

        for m in moves:
            board.push(m)
            score = self._alphabeta(board, self.config.depth - 1, -math.inf, math.inf)
            board.pop()

            # Engine plays White => maximize; Black => minimize
            if best_score is None:
                best_score = score
                best_moves = [m]
                continue

            if self.color == chess.WHITE:
                if score > best_score:
                    best_score = score
                    best_moves = [m]
                elif score == best_score:
                    best_moves.append(m)
            else:
                if score < best_score:
                    best_score = score
                    best_moves = [m]
                elif score == best_score:
                    best_moves.append(m)

        # Add slight randomness among top moves
        if len(best_moves) == 1 or self.config.randomness <= 0:
            return best_moves[0]

        k = max(1, int(round(len(best_moves) * self.config.randomness)))
        pick_from = best_moves[:k]
        return random.choice(pick_from)

    def _alphabeta(self, board: chess.Board, depth: int, alpha: float, beta: float) -> float:
        if depth <= 0 or board.is_game_over():
            return self.evaluate(board)

        moves = list(board.legal_moves)
        if not moves:
            return self.evaluate(board)

        if board.turn == chess.WHITE:
            value = -math.inf
            for m in moves:
                board.push(m)
                value = max(value, self._alphabeta(board, depth - 1, alpha, beta))
                board.pop()
                alpha = max(alpha, value)
                if alpha >= beta:
                    break
            return value
        else:
            value = math.inf
            for m in moves:
                board.push(m)
                value = min(value, self._alphabeta(board, depth - 1, alpha, beta))
                board.pop()
                beta = min(beta, value)
                if alpha >= beta:
                    break
            return value

    def evaluate(self, board: chess.Board) -> float:
        # Terminal
        if board.is_checkmate():
            # side to move is checkmated
            return -100000 if board.turn == chess.WHITE else 100000
        if board.is_stalemate() or board.is_insufficient_material():
            return 0

        score = 0

        # Material + PST
        for pt, val in PIECE_VALUE.items():
            for sq in board.pieces(pt, chess.WHITE):
                score += val + pst_value(pt, chess.WHITE, sq)
            for sq in board.pieces(pt, chess.BLACK):
                score -= val + pst_value(pt, chess.BLACK, sq)

        # Small mobility term (avoid huge cost)
        mob = board.legal_moves.count()
        score += (mob * 0.5) if board.turn == chess.WHITE else -(mob * 0.5)

        # In-check penalty
        if board.is_check():
            score += -25 if board.turn == chess.WHITE else 25

        return score
