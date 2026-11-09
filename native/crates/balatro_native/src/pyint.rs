//! Python integer semantics the observation needs (Sol amendment 5), shared by pieces B, C, D, O.
//!
//! - `int(x)` of a float truncates toward zero into an unbounded int and raises on inf/nan:
//!   [`py_int_from_f64`]. Every finite f64 truncates to an integer that fits in [`BigInt`]; values with
//!   magnitude below 2^127 also fit [`i128`] ([`py_int_from_f64_i128`]).
//! - `a / b` of two Python ints is the correctly rounded quotient of the exact integers
//!   (`long_true_divide`): [`py_truediv_int`]. It equals `a as f64 / b as f64` when both magnitudes are
//!   at most 2^53 (exact operands, one IEEE rounding); otherwise it is computed in big integers.
//!   Results that overflow f64 raise `OverflowError` in Python and return `Err` here; results in the
//!   subnormal range are not supported (`Err`), which no Red Deck White Stake quantity reaches.

use num_bigint::{BigInt, Sign};
use num_traits::{Signed, ToPrimitive, Zero};

#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PyNumError {
    /// `int(inf)` / `int(nan)`: Python raises OverflowError / ValueError.
    NonFinite(String),
    /// `ZeroDivisionError`.
    ZeroDivision,
    /// `OverflowError: integer division result too large for a float`.
    Overflow,
    /// The quotient is below f64's normal range (not ported).
    Subnormal,
}

impl std::fmt::Display for PyNumError {
    fn fmt(&self, f: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        write!(f, "{self:?}")
    }
}

impl std::error::Error for PyNumError {}

/// `int(x)` for a float: truncation toward zero; Err on inf or nan (Python raises).
pub fn py_int_from_f64(x: f64) -> Result<BigInt, PyNumError> {
    if !x.is_finite() {
        return Err(PyNumError::NonFinite(format!("int({x})")));
    }
    let t = x.trunc();
    if t.abs() < 9.0e15 {
        return Ok(BigInt::from(t as i64));
    }
    // |t| >= 2^53: an exact integer m * 2^e.
    let bits = t.to_bits();
    let exp = ((bits >> 52) & 0x7ff) as i64 - 1075;
    let mant = (bits & ((1u64 << 52) - 1)) | (1u64 << 52);
    let mut v = BigInt::from(mant);
    if exp >= 0 {
        v <<= exp as usize;
    } else {
        v >>= (-exp) as usize; // cannot happen for |t| >= 2^53, kept for completeness
    }
    Ok(if t < 0.0 { -v } else { v })
}

/// `int(x)` as an i128; Err on inf, nan, or a magnitude of 2^127 or more.
pub fn py_int_from_f64_i128(x: f64) -> Result<i128, PyNumError> {
    py_int_from_f64(x)?.to_i128().ok_or(PyNumError::Overflow)
}

const TWO53: u64 = 1u64 << 53;

/// Python's `a / b` for ints: correctly rounded (round half to even) true division.
pub fn py_truediv_int(a: &BigInt, b: &BigInt) -> Result<f64, PyNumError> {
    if b.is_zero() {
        return Err(PyNumError::ZeroDivision);
    }
    if let (Some(x), Some(y)) = (a.to_i64(), b.to_i64())
        && x.unsigned_abs() <= TWO53
        && y.unsigned_abs() <= TWO53
    {
        return Ok(x as f64 / y as f64);
    }
    if a.is_zero() {
        return Ok(if b.is_negative() { -0.0 } else { 0.0 });
    }
    let neg = (a.sign() == Sign::Minus) != (b.sign() == Sign::Minus);
    let (na, nb) = (a.abs(), b.abs());
    // Scale so the integer quotient has 55..=56 significant bits, keep a sticky bit, then let the
    // u64 -> f64 conversion (round half to even) round once to 53 bits.
    let la = na.bits() as i64;
    let lb = nb.bits() as i64;
    let shift = 55 - (la - lb); // quotient of na<<shift / nb has 55 or 56 bits
    let (num, den) = if shift >= 0 {
        (na << shift as usize, nb)
    } else {
        (na, nb << (-shift) as usize)
    };
    let q = &num / &den;
    let r = &num - &q * &den;
    let mut q64 = q.to_u64().expect("quotient fits 57 bits");
    if !r.is_zero() {
        q64 |= 1;
    }
    let qf = q64 as f64; // exact rounding: q64 has <= 57 bits, the sticky bit breaks ties correctly
    // result = qf * 2^-shift; check the range before scaling.
    let e = (qf.log2().floor() as i64) - shift;
    if e > 1023 {
        return Err(PyNumError::Overflow);
    }
    if e < -1022 {
        return Err(PyNumError::Subnormal);
    }
    let v = scale_pow2(qf, -shift);
    if v.is_infinite() {
        return Err(PyNumError::Overflow);
    }
    Ok(if neg { -v } else { v })
}

/// `x * 2^k` exactly (no rounding while the result stays normal).
fn scale_pow2(mut x: f64, mut k: i64) -> f64 {
    while k > 1000 {
        x *= 2f64.powi(1000);
        k -= 1000;
    }
    while k < -1000 {
        x *= 2f64.powi(-1000);
        k += 1000;
    }
    x * 2f64.powi(k as i32)
}

/// Convenience: `a / b` for i128 operands.
pub fn py_truediv_i128(a: i128, b: i128) -> Result<f64, PyNumError> {
    if b != 0 && a.unsigned_abs() <= u128::from(TWO53) && b.unsigned_abs() <= u128::from(TWO53) {
        return Ok(a as f64 / b as f64);
    }
    py_truediv_int(&BigInt::from(a), &BigInt::from(b))
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn small_and_large() {
        assert_eq!(py_truediv_i128(1, 3).unwrap(), 1.0 / 3.0);
        assert_eq!(py_truediv_i128(300, 285).unwrap(), 300.0 / 285.0);
        // (2^53 + 1) / 1 rounds to even: 2^53 (an f64 cast of the numerator would do the same here)
        assert_eq!(py_truediv_i128((1 << 53) + 1, 1).unwrap(), 9007199254740992.0);
        // (2^53 + 3) / 1 -> 2^53 + 4
        assert_eq!(py_truediv_i128((1 << 53) + 3, 1).unwrap(), 9007199254740996.0);
        // A case where naive f64 division double-rounds: Python gives 3002399751580331.0
        // for (3*2^53 + 1) // 3 ... verified exactly: (3*2^53+1)/3 = 2^53 + 1/3 -> 2^53
        assert_eq!(py_truediv_i128(3 * (1 << 53) + 1, 3).unwrap(), 9007199254740992.0);
        assert_eq!(py_truediv_i128(-7, 2).unwrap(), -3.5);
        assert!(py_truediv_i128(1, 0).is_err());
        assert_eq!(py_int_from_f64(-2.7).unwrap(), BigInt::from(-2));
        assert_eq!(py_int_from_f64(1e20).unwrap(), BigInt::from(100000000000000000000i128));
        assert!(py_int_from_f64(f64::INFINITY).is_err());
        assert!(py_int_from_f64(f64::NAN).is_err());
        let big = py_int_from_f64(1e300).unwrap();
        assert_eq!(py_truediv_int(&big, &BigInt::from(1)).unwrap(), 1e300);
        assert_eq!(py_truediv_int(&big, &py_int_from_f64(1e299).unwrap()).unwrap(), 1e300 / 1e299);
        let huge = BigInt::from(1) << 1100usize;
        assert_eq!(py_truediv_int(&huge, &BigInt::from(1)), Err(PyNumError::Overflow));
    }
}
