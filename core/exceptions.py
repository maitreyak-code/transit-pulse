"""Custom exception hierarchy for the Campus Bus Pass & Seat Booking System."""


class BusSystemError(Exception):
    """Base exception for all campus bus system errors."""

    status_code = 400


class ValidationError(BusSystemError):
    """Raised when input data fails validation."""

    status_code = 400


class RouteNotFoundError(BusSystemError):
    """Raised when a requested route number does not exist."""

    status_code = 404


class BookingNotFoundError(BusSystemError):
    """Raised when a booking ID cannot be found."""

    status_code = 404


class PassNotFoundError(BusSystemError):
    """Raised when a bus pass ID cannot be found."""

    status_code = 404


class DoubleBookingError(BusSystemError):
    """Raised when a student tries to book more than one seat on the same trip."""

    status_code = 409


class BusFullError(BusSystemError):
    """Raised when all seats on a trip are already occupied."""

    status_code = 409
