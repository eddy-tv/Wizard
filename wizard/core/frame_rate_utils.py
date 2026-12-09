# coding: utf-8
# Author: Leo BRUNEL
# Contact: contact@leobrunel.com

# This file is part of Wizard

# MIT License

# Copyright (c) 2021 Leo brunel

# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:

# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.

# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

"""
Helpers for project frame rates, which can be integers (24, 25) or
fractional NTSC-style rates (23.976, 29.97).

Frame rates are stored with at most 3 decimals. Whole values are always
stored as int, so existing integer projects keep reading back as int
and "24" never turns into "24.0".
"""

# Python modules
import logging
from fractions import Fraction

logger = logging.getLogger(__name__)

DECIMALS = 3

# Rounded display value -> exact rational (numerator, denominator)
NTSC_RATES = {
    23.976: (24000, 1001),
    29.97: (30000, 1001),
    47.952: (48000, 1001),
    59.94: (60000, 1001),
    119.88: (120000, 1001),
}


def normalize(frame_rate, default=None):
    """
    Normalizes a frame rate value.

    Args:
        frame_rate (int, float or str): The frame rate to normalize.
        default (int or float, optional): Returned when frame_rate is invalid.

    Returns:
        int or float: An int when the rate is whole, otherwise a float
                      rounded to 3 decimals. `default` if the value is
                      invalid or not strictly positive.
    """
    try:
        value = round(float(frame_rate), DECIMALS)
    except (TypeError, ValueError):
        return default
    if value <= 0:
        return default
    if value.is_integer():
        return int(value)
    return value


def to_string(frame_rate):
    """
    Returns a display string for a frame rate, e.g. "24" or "23.976".
    """
    value = normalize(frame_rate)
    if value is None:
        return str(frame_rate)
    return str(value)


def to_fraction(frame_rate):
    """
    Returns the exact rational form of a frame rate as (numerator, denominator).
    NTSC rates such as 23.976 map to 24000/1001.
    """
    value = normalize(frame_rate)
    if value is None:
        return None
    if value in NTSC_RATES:
        return NTSC_RATES[value]
    if isinstance(value, int):
        return (value, 1)
    fraction = Fraction(int(round(value * 10**DECIMALS)), 10**DECIMALS)
    return (fraction.numerator, fraction.denominator)


def to_fraction_string(frame_rate):
    """
    Returns the exact rational form of a frame rate as a string usable
    by ffmpeg, e.g. "24" or "24000/1001".
    """
    fraction = to_fraction(frame_rate)
    if fraction is None:
        return str(frame_rate)
    numerator, denominator = fraction
    if denominator == 1:
        return str(numerator)
    return f"{numerator}/{denominator}"


def to_exact_float(frame_rate):
    """
    Returns the exact float value of a frame rate (23.976 -> 23.976023...).
    """
    fraction = to_fraction(frame_rate)
    if fraction is None:
        return None
    return fraction[0] / fraction[1]
