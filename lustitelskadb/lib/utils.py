# -*- coding: utf-8 -*-
'''
Utilities.

Created on 16. 10. 2024

@author: jarda
'''

from lustitelskadb import model
from lustitelskadb.model import DBSession

from datetime import datetime, time, timedelta

from io import BytesIO
from pathlib import Path

from PIL import Image


def encode(obj, code):
    """
    Encode Python2 + Python 3 compatibility function.
    """
    try:
        unicode
        return obj.encode(code)
    except:
        return obj


def decode(obj, code):
    """
    Decode Python2 + Python 3 compatibility function
    """

    if hasattr(obj, 'decode'):
        return obj.decode(code)
    else:
        return obj


__all__ = (
    'parse_guesswords_result',
    'assemble_game_scoresheet', 'assemble_warmergame_scoresheet',
    'today_game_no', 'today_warmergame_date',
    'user_rank_hours_offset', 'image_to_webp'
)

scoring = {
    0: 0,
    1: 6,
    2: 5,
    3: 4,
    4: 3,
    5: 2
}

user_rank_hours_offset = {
    1: 0,
    2: 5,
    3: 10,
    4: 15,
    5: 20
}

HADEJSLOVA_STARTDATE = datetime(2022, 1, 14, 18)


class NamedBytesIO(BytesIO):
    def __init__(self, name):
        super(NamedBytesIO, self).__init__()
        self.name = name


def image_to_webp(upload, quality=85, lossless=False, method=4):
    filename = Path(encode(upload.filename, 'utf-8')).stem + '.webp'
    output = NamedBytesIO(decode(filename, 'utf-8'))

    upload.file.seek(0)

    with Image.open(upload.file).convert("RGBA") as image:
        image.save(
            output,
            format='WEBP',
            quality=quality,
            lossless=lossless,
            method=method
        )

    output.seek(0)
    upload.file.seek(0)

    return output


def parse_guesswords_result(sp_result):
    """Parse Guess Words result."""
    parsed_vals = {
        'game_no': None,
        'step': None,
        'time': None
    }
    tr = None

    # Find day number, step and time
    for i, s in enumerate(sp_result):
        if s.find('#den') != -1:
            parsed_vals['game_no'] = int(s.lstrip('#den')) if s.lstrip(
                '#den').isdigit() else None
        elif s.find('#krok') != -1:
            parsed_vals['step'] = int(s.lstrip('#krok')) if s.lstrip(
                '#krok').isdigit() else None
        elif s == u"Čas:":
            tr = i

    # Parse time from 1st row (minutes) and 2nd row (seconds) after row "Čas:"
    if tr is not None and len(sp_result) >= tr+2 and sp_result[tr+1].endswith('min') and sp_result[tr+2].endswith('s'):
        parsed_vals['time'] = int(sp_result[tr+1].rstrip('min')) * 60 + int(sp_result[tr+2].rstrip(
            's')) if sp_result[tr+1].rstrip('min').isdigit() and sp_result[tr+2].rstrip('s').isdigit() else None

    # Unicorns has no time in result
    if parsed_vals['step'] == 1 and parsed_vals['time'] == None:
        parsed_vals['time'] = 0

    return parsed_vals


def assemble_game_scoresheet(game_no, dbflush=True):
    """Assemble Game Scoresheet"""
    game = DBSession.query(model.GameResult).filter(model.GameResult.game_no == game_no)
    if game_no % 7 == 5:
        game = game.order_by(model.GameResult.game_rows == None, model.GameResult.game_result_time == None,
                             model.GameResult.wednesday_challenge.desc(), model.GameResult.game_result_time,
                             model.GameResult.game_rows, model.GameResult.game_time.desc())
    else:
        game = game.order_by(model.GameResult.game_rows == None, model.GameResult.game_result_time == None,
                             model.GameResult.game_result_time, model.GameResult.game_rows,
                             model.GameResult.game_time.desc())

    next_place = 1
    recentplace_counter = 0
    prev_row = None

    for row in game.all():
        if row.game_rows:
            if not (prev_row and prev_row.game_time == row.game_time and prev_row.game_rows == row.game_rows and prev_row.game_result_time == row.game_result_time):
                next_place += recentplace_counter
                recentplace_counter = 0
            if game_no % 7 == 5 and prev_row and prev_row.wednesday_challenge and not row.wednesday_challenge:
                next_place = 1
                recentplace_counter = 0
                if prev_row.game_rank > 5:
                    prev_row.game_points = 0
            if row.game_rows == 1:
                row.game_rank = 0
                row.game_game_points = 0
            else:
                row.game_rank = next_place
                row.game_points = scoring.get(next_place, 1)
                recentplace_counter += 1
        else:
            if prev_row and prev_row.game_rows and prev_row.game_rank > 5:
                prev_row.game_points = 0
            if next_place > 0:
                next_place = -1
                recentplace_counter = 0
            if game_no % 7 == 5 and prev_row and prev_row.wednesday_challenge and not row.wednesday_challenge:
                next_place = -1
                recentplace_counter = 0
            if not (
                    prev_row and prev_row.game_time == row.game_time and prev_row.game_rows == row.game_rows and prev_row.game_result_time == row.game_result_time):
                next_place -= recentplace_counter
                recentplace_counter = 0
            row.game_rank = next_place
            row.game_points = 0
            recentplace_counter += 1

        prev_row = row

    if row.game_rows and row.game_rank > 5:
        row.game_points = 0

    if dbflush:
        DBSession.flush()

    return 0


def assemble_warmergame_scoresheet(game_date, dbflush=True):
    """Assemble Warmer Game Scoresheet."""
    game = DBSession.query(model.WarmerGameResult).filter(model.WarmerGameResult.game_date == game_date)
    game = game.order_by(model.WarmerGameResult.game_guesses)

    next_place = 1
    recentplace_counter = 0
    prev_row = None

    for row in game.all():
        if not (prev_row and prev_row.game_guesses == row.game_guesses):
            next_place += recentplace_counter
            recentplace_counter = 0

        row.game_rank = next_place
        row.game_points = scoring.get(next_place, 1)
        recentplace_counter += 1

        prev_row = row

    if prev_row:
        prev_row.game_points = 0

    if dbflush:
        DBSession.flush()

    return 0


def today_game_no():
    """Count today's game no."""
    now = datetime.now()
    td = timedelta(1)
    if now.hour < 18:
        game_begin = datetime((now - td).year, (now - td).month, (now - td).day, 18)
        game_finish = datetime(now.year, now.month, now.day, 17, 59, 59, 999999)
    else:
        game_begin = datetime(now.year, now.month, now.day, 18)
        game_finish = datetime((now + td).year, (now + td).month, (now + td).day, 17, 59, 59, 999999)

    return (game_finish - HADEJSLOVA_STARTDATE).days


def today_warmergame_date():
    """Count today's Warmer game date."""

    now = datetime.now()
    today_game = datetime.today() if now.time() >= time(3, 0) else datetime.today() - timedelta(days=1)

    return today_game
