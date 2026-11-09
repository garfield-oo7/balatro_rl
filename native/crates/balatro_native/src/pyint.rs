//! Python integer semantics the observation needs (Sol amendment 5, build review r1 finding 6), shared by
//! pieces B, C, D, O and S. Nothing here is bounded: every Python int is a [`PyInt`], which is an `i128` while
//! the value fits (the fast path) and a [`BigInt`] otherwise.
//!
//! - `int(x)` of a float truncates toward zero into an unbounded int: [`PyInt::from_f64`] ([`py_int_from_f64`]
//!   for a bare `BigInt`). `int(nan)` raises `ValueError: cannot convert float NaN to integer`, `int(±inf)`
//!   raises `OverflowError: cannot convert float infinity to integer` ([`PyNumError::NanToInt`],
//!   [`PyNumError::InfToInt`]).
//! - `a / b` of two Python ints is CPython's `long_true_divide` (`Objects/longobject.c`): the correctly rounded
//!   (round half to even) quotient of the exact integers, subnormal results included; a result that rounds to
//!   2^1024 or more raises `OverflowError: integer division result too large for a float`
//!   ([`PyNumError::DivOverflow`]); `b == 0` raises `ZeroDivisionError: division by zero`. Both operands
//!   below 2^53 in magnitude take one IEEE division (exact operands, one rounding), as CPython does.
//! - `float(a)` of an int (an int meeting a float in `/`, `math.log1p`, or a `float` argument of a PyO3 call)
//!   is `PyLong_AsDouble`: round half to even; a value that rounds to 2^1024 or more raises
//!   `OverflowError: int too large to convert to float` ([`PyNumError::IntToFloat`]): [`PyInt::to_f64`].
//! - Comparisons of ints (and of an int with a float, which Python makes exactly) are exact: [`PyInt`]'s `Ord`.

use std::cmp::Ordering;
use std::fmt;
use std::str::FromStr;

use num_bigint::{BigInt, Sign};
use num_traits::{Signed, ToPrimitive, Zero};

/// A Python arithmetic exception at the point Python raises it. `py.rs` maps each to the Python type and message.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PyNumError {
    /// `int(nan)`: `ValueError: cannot convert float NaN to integer`.
    NanToInt,
    /// `int(inf)` / `int(-inf)`: `OverflowError: cannot convert float infinity to integer`.
    InfToInt,
    /// `ZeroDivisionError: division by zero` (int / int).
    ZeroDivision,
    /// `OverflowError: integer division result too large for a float` (int / int).
    DivOverflow,
    /// `OverflowError: int too large to convert to float` (`float(int)`, `PyLong_AsDouble`).
    IntToFloat,
}

impl PyNumError {
    /// Python's exception class name.
    pub fn py_type(&self) -> &'static str {
        match self {
            PyNumError::NanToInt => "ValueError",
            PyNumError::ZeroDivision => "ZeroDivisionError",
            PyNumError::InfToInt | PyNumError::DivOverflow | PyNumError::IntToFloat => "OverflowError",
        }
    }

    /// Python's message (CPython 3.13).
    pub fn message(&self) -> &'static str {
        match self {
            PyNumError::NanToInt => "cannot convert float NaN to integer",
            PyNumError::InfToInt => "cannot convert float infinity to integer",
            PyNumError::ZeroDivision => "division by zero",
            PyNumError::DivOverflow => "integer division result too large for a float",
            PyNumError::IntToFloat => "int too large to convert to float",
        }
    }
}

impl fmt::Display for PyNumError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{}: {}", self.py_type(), self.message())
    }
}

impl std::error::Error for PyNumError {}

// ------------------------------------------------------------------------------------------------ PyInt

/// A Python int. Invariant: `Big` only holds values outside `i128` (so equal values have one representation and
/// the derived `PartialEq`/`Hash` are value equality).
#[derive(Clone, Debug, PartialEq, Eq, Hash)]
pub enum PyInt {
    Small(i128),
    Big(BigInt),
}

impl PyInt {
    pub const ZERO: PyInt = PyInt::Small(0);

    /// Normalises a `BigInt` (Small when it fits).
    pub fn from_big(b: BigInt) -> PyInt {
        match b.to_i128() {
            Some(v) => PyInt::Small(v),
            None => PyInt::Big(b),
        }
    }

    pub fn to_big(&self) -> BigInt {
        match self {
            PyInt::Small(v) => BigInt::from(*v),
            PyInt::Big(b) => b.clone(),
        }
    }

    /// The value as an i128, when it fits.
    pub fn as_i128(&self) -> Option<i128> {
        match self {
            PyInt::Small(v) => Some(*v),
            PyInt::Big(_) => None,
        }
    }

    /// `int(x)` for a float.
    #[inline]
    pub fn from_f64(x: f64) -> Result<PyInt, PyNumError> {
        if x.is_nan() {
            return Err(PyNumError::NanToInt);
        }
        if x.is_infinite() {
            return Err(PyNumError::InfToInt);
        }
        let t = x.trunc();
        if t.abs() < TWO127_F64 {
            return Ok(PyInt::Small(t as i128)); // exact: an integral float below 2^127
        }
        Ok(PyInt::from_big(big_of_integral_f64(t))) // -2^127 is Small
    }

    /// `a / b` (Python true division of two ints).
    #[inline]
    pub fn truediv(&self, b: &PyInt) -> Result<f64, PyNumError> {
        if let (PyInt::Small(x), PyInt::Small(y)) = (self, b) {
            return truediv_i128(*x, *y);
        }
        py_truediv_int(&self.to_big(), &b.to_big())
    }

    /// `float(a)` (`PyLong_AsDouble`).
    pub fn to_f64(&self) -> Result<f64, PyNumError> {
        match self {
            PyInt::Small(v) => Ok(*v as f64), // Rust's int -> float cast rounds to nearest, ties to even
            PyInt::Big(b) => big_to_f64(b),
        }
    }

    pub fn is_negative(&self) -> bool {
        match self {
            PyInt::Small(v) => *v < 0,
            PyInt::Big(b) => b.is_negative(),
        }
    }

    pub fn is_positive(&self) -> bool {
        match self {
            PyInt::Small(v) => *v > 0,
            PyInt::Big(b) => b.is_positive(),
        }
    }

    /// `a + b`.
    pub fn add(&self, b: &PyInt) -> PyInt {
        if let (PyInt::Small(x), PyInt::Small(y)) = (self, b)
            && let Some(s) = x.checked_add(*y)
        {
            return PyInt::Small(s);
        }
        PyInt::from_big(self.to_big() + b.to_big())
    }

    /// `a - b`.
    pub fn sub(&self, b: &PyInt) -> PyInt {
        if let (PyInt::Small(x), PyInt::Small(y)) = (self, b)
            && let Some(s) = x.checked_sub(*y)
        {
            return PyInt::Small(s);
        }
        PyInt::from_big(self.to_big() - b.to_big())
    }

    /// `a * b`.
    pub fn mul(&self, b: &PyInt) -> PyInt {
        if let (PyInt::Small(x), PyInt::Small(y)) = (self, b)
            && let Some(s) = x.checked_mul(*y)
        {
            return PyInt::Small(s);
        }
        PyInt::from_big(self.to_big() * b.to_big())
    }

    /// Python `max(a, b)`: `a` unless `b > a`.
    pub fn py_max(self, b: PyInt) -> PyInt {
        if b > self { b } else { self }
    }

    /// Exact comparison with a float, as Python compares an int with a float (`float_richcompare`); NaN compares
    /// unordered (None).
    pub fn cmp_f64(&self, x: f64) -> Option<Ordering> {
        if x.is_nan() {
            return None;
        }
        if x.is_infinite() {
            return Some(if x > 0.0 { Ordering::Less } else { Ordering::Greater });
        }
        // An int vs a finite float: compare with floor(x), and on equality the fraction decides.
        let fl = x.floor();
        let ord = self.cmp(&PyInt::from_f64(fl).expect("finite"));
        Some(match ord {
            Ordering::Equal if x > fl => Ordering::Less,
            o => o,
        })
    }
}

impl Default for PyInt {
    fn default() -> PyInt {
        PyInt::ZERO
    }
}

impl From<i128> for PyInt {
    fn from(v: i128) -> PyInt {
        PyInt::Small(v)
    }
}
impl From<i64> for PyInt {
    fn from(v: i64) -> PyInt {
        PyInt::Small(i128::from(v))
    }
}
impl From<u64> for PyInt {
    fn from(v: u64) -> PyInt {
        PyInt::Small(i128::from(v))
    }
}
impl From<i32> for PyInt {
    fn from(v: i32) -> PyInt {
        PyInt::Small(i128::from(v))
    }
}
impl From<u32> for PyInt {
    fn from(v: u32) -> PyInt {
        PyInt::Small(i128::from(v))
    }
}
impl From<usize> for PyInt {
    fn from(v: usize) -> PyInt {
        PyInt::Small(v as i128)
    }
}
impl From<BigInt> for PyInt {
    fn from(b: BigInt) -> PyInt {
        PyInt::from_big(b)
    }
}

impl Ord for PyInt {
    fn cmp(&self, o: &PyInt) -> Ordering {
        match (self, o) {
            (PyInt::Small(a), PyInt::Small(b)) => a.cmp(b),
            // a Big is outside i128, so its sign decides against any Small
            (PyInt::Small(_), PyInt::Big(b)) => {
                if b.is_negative() {
                    Ordering::Greater
                } else {
                    Ordering::Less
                }
            }
            (PyInt::Big(a), PyInt::Small(_)) => {
                if a.is_negative() {
                    Ordering::Less
                } else {
                    Ordering::Greater
                }
            }
            (PyInt::Big(a), PyInt::Big(b)) => a.cmp(b),
        }
    }
}

impl PartialOrd for PyInt {
    fn partial_cmp(&self, o: &PyInt) -> Option<Ordering> {
        Some(self.cmp(o))
    }
}

/// `str(a)` / `repr(a)`: plain decimal.
impl fmt::Display for PyInt {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            PyInt::Small(v) => write!(f, "{v}"),
            PyInt::Big(b) => write!(f, "{b}"),
        }
    }
}

impl FromStr for PyInt {
    type Err = num_bigint::ParseBigIntError;
    fn from_str(s: &str) -> Result<PyInt, Self::Err> {
        Ok(PyInt::from_big(s.parse::<BigInt>()?))
    }
}

/// JSON: a `Small` as a number (as before: i128 through serde_json); a `Big` as a decimal string (serde_json
/// without `arbitrary_precision` cannot write the bare literal Python's `json` would write).
impl serde::Serialize for PyInt {
    fn serialize<S: serde::Serializer>(&self, s: S) -> Result<S::Ok, S::Error> {
        match self {
            PyInt::Small(v) => s.serialize_i128(*v),
            PyInt::Big(b) => s.serialize_str(&b.to_string()),
        }
    }
}

impl<'de> serde::Deserialize<'de> for PyInt {
    fn deserialize<D: serde::Deserializer<'de>>(d: D) -> Result<PyInt, D::Error> {
        struct V;
        impl serde::de::Visitor<'_> for V {
            type Value = PyInt;
            fn expecting(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str("an integer or a decimal string")
            }
            fn visit_i64<E: serde::de::Error>(self, v: i64) -> Result<PyInt, E> {
                Ok(PyInt::from(v))
            }
            fn visit_u64<E: serde::de::Error>(self, v: u64) -> Result<PyInt, E> {
                Ok(PyInt::from(v))
            }
            fn visit_i128<E: serde::de::Error>(self, v: i128) -> Result<PyInt, E> {
                Ok(PyInt::from(v))
            }
            fn visit_u128<E: serde::de::Error>(self, v: u128) -> Result<PyInt, E> {
                Ok(PyInt::from_big(BigInt::from(v)))
            }
            fn visit_str<E: serde::de::Error>(self, v: &str) -> Result<PyInt, E> {
                v.parse().map_err(E::custom)
            }
        }
        d.deserialize_any(V)
    }
}

// ------------------------------------------------------------------------------------------------ functions

/// 2^127 as an f64 (exact).
const TWO127_F64: f64 = 170141183460469231731687303715884105728.0;
const TWO53: u128 = 1u128 << 53;
const DBL_MANT_DIG: i64 = 53;
const DBL_MAX_EXP: i64 = 1024;
const DBL_MIN_EXP: i64 = -1021;

/// An integral finite float as a BigInt (exact).
fn big_of_integral_f64(t: f64) -> BigInt {
    let bits = t.to_bits();
    let biased = ((bits >> 52) & 0x7ff) as i64;
    if biased == 0 {
        return BigInt::zero(); // only ±0 is integral among subnormals
    }
    let exp = biased - 1075;
    let mant = (bits & ((1u64 << 52) - 1)) | (1u64 << 52);
    let mut v = BigInt::from(mant);
    if exp >= 0 {
        v <<= exp as usize;
    } else {
        v >>= (-exp) as usize; // t is integral: the shifted-out bits are zero
    }
    if t < 0.0 { -v } else { v }
}

/// `int(x)` for a float, as a bare BigInt.
pub fn py_int_from_f64(x: f64) -> Result<BigInt, PyNumError> {
    Ok(PyInt::from_f64(x)?.to_big())
}

/// 2^k as an f64 for k in [-1022, 1023].
fn pow2(k: i64) -> f64 {
    debug_assert!((-1022..=1023).contains(&k));
    f64::from_bits(((k + 1023) as u64) << 52)
}

/// `ldexp(x, k)` for an integral `x >= 0` with at most 64 bits, where the result is exactly representable (or
/// overflows, which the callers rule out first): staged so that no intermediate goes subnormal.
fn ldexp_exact(mut x: f64, mut k: i64) -> f64 {
    while k > 1023 {
        x *= pow2(1023);
        k -= 1023;
    }
    while k < -1022 {
        x *= pow2(-1022);
        k += 1022;
    }
    x * pow2(k)
}

#[inline]
fn truediv_i128(a: i128, b: i128) -> Result<f64, PyNumError> {
    if b == 0 {
        return Err(PyNumError::ZeroDivision);
    }
    if a.unsigned_abs() < TWO53 && b.unsigned_abs() < TWO53 {
        return Ok(a as f64 / b as f64); // exact operands, one IEEE rounding (CPython's fast path)
    }
    py_truediv_int(&BigInt::from(a), &BigInt::from(b))
}

/// Python's `a / b` for ints: a port of CPython's `long_true_divide` (round half to even, subnormals,
/// `OverflowError` past f64's range).
pub fn py_truediv_int(a: &BigInt, b: &BigInt) -> Result<f64, PyNumError> {
    if b.is_zero() {
        return Err(PyNumError::ZeroDivision);
    }
    let negate = (a.sign() == Sign::Minus) != (b.sign() == Sign::Minus);
    let signed = |v: f64| if negate { -v } else { v };
    if a.is_zero() {
        return Ok(signed(0.0));
    }
    let (na, nb) = (a.magnitude(), b.magnitude());
    if na.bits() <= 53 && nb.bits() <= 53 {
        // |a|, |b| < 2^53: exact as floats; one IEEE division (CPython's fast path)
        let (x, y) = (na.to_u64().expect("53 bits") as f64, nb.to_u64().expect("53 bits") as f64);
        return Ok(signed(x / y));
    }
    let diff = na.bits() as i64 - nb.bits() as i64;
    if diff > DBL_MAX_EXP {
        return Err(PyNumError::DivOverflow);
    }
    if diff < DBL_MIN_EXP - DBL_MANT_DIG - 1 {
        return Ok(signed(0.0)); // underflow to zero
    }
    // x = a * 2^-shift, rounded toward zero, with `inexact` recording lost bits.
    let shift = diff.max(DBL_MIN_EXP) - DBL_MANT_DIG - 2;
    let mut inexact = false;
    let x = if shift <= 0 {
        na << ((-shift) as usize)
    } else {
        let s = shift as u64;
        if na.trailing_zeros().is_some_and(|tz| tz < s) {
            inexact = true;
        }
        na >> (shift as usize)
    };
    let (q, r) = (&x / nb, &x % nb);
    if !r.is_zero() {
        inexact = true;
    }
    let x_bits = q.bits() as i64;
    // DBL_MANT_DIG significant bits plus 2 or 3 extra; fewer in the subnormal range.
    let extra_bits = x_bits.max(DBL_MIN_EXP - shift) - DBL_MANT_DIG;
    debug_assert!(extra_bits == 2 || extra_bits == 3, "extra_bits {extra_bits}");
    // q fits 64 bits: x_bits <= 56 here.
    let mut low = q.to_u64().expect("quotient below 2^57");
    let mask = 1u64 << (extra_bits - 1);
    let sticky = low | u64::from(inexact);
    if sticky & mask != 0 && sticky & (3 * mask - 1) != 0 {
        low += mask;
    }
    low &= !(2 * mask - 1);
    let dx = low as f64; // exact: at most 54 significant bits after rounding, a multiple of 2^extra_bits
    if shift + x_bits >= DBL_MAX_EXP && (shift + x_bits > DBL_MAX_EXP || dx == ldexp_exact(1.0, x_bits)) {
        return Err(PyNumError::DivOverflow);
    }
    Ok(signed(ldexp_exact(dx, shift)))
}

/// `float(a)` for an int outside i128: round half to even on the top bits with a sticky bit; `OverflowError` when
/// the rounded value reaches 2^1024.
fn big_to_f64(b: &BigInt) -> Result<f64, PyNumError> {
    let m = b.magnitude();
    let nbits = m.bits();
    if nbits <= 64 {
        let v = m.to_u64().expect("64 bits") as f64; // correctly rounded
        return Ok(if b.is_negative() { -v } else { v });
    }
    if nbits > 1024 {
        return Err(PyNumError::IntToFloat);
    }
    // keep the top 64 bits; a nonzero remainder sets the lowest kept bit (sticky, 11 bits below the rounding point)
    let drop = nbits - 64;
    let mut top = (m >> drop as usize).to_u64().expect("64 bits");
    if m.trailing_zeros().is_some_and(|tz| tz < drop) {
        top |= 1;
    }
    let r = top as f64; // one rounding to 53 bits; may round up to 2^64
    let e = (drop as i64) + if r >= 18446744073709551616.0 { 65 } else { 64 }; // bit length of the rounded value
    if e > DBL_MAX_EXP {
        return Err(PyNumError::IntToFloat);
    }
    let v = ldexp_exact(r, drop as i64);
    Ok(if b.is_negative() { -v } else { v })
}

#[cfg(test)]
mod tests {
    use super::*;

    fn p(s: &str) -> PyInt {
        s.parse().unwrap()
    }

    #[test]
    fn small_and_large() {
        let d = |a: i128, b: i128| PyInt::from(a).truediv(&PyInt::from(b));
        assert_eq!(d(1, 3).unwrap(), 1.0 / 3.0);
        assert_eq!(d(300, 285).unwrap(), 300.0 / 285.0);
        assert_eq!(d((1 << 53) + 1, 1).unwrap(), 9007199254740992.0);
        assert_eq!(d((1 << 53) + 3, 1).unwrap(), 9007199254740996.0);
        assert_eq!(d(3 * (1 << 53) + 1, 3).unwrap(), 9007199254740992.0);
        assert_eq!(d(-7, 2).unwrap(), -3.5);
        assert_eq!(d(0, -5).unwrap().to_bits(), (-0.0f64).to_bits());
        assert_eq!(d(1, 0), Err(PyNumError::ZeroDivision));
        assert_eq!(PyInt::from_f64(-2.7).unwrap(), PyInt::from(-2i64));
        assert_eq!(PyInt::from_f64(f64::INFINITY), Err(PyNumError::InfToInt));
        assert_eq!(PyInt::from_f64(f64::NEG_INFINITY), Err(PyNumError::InfToInt));
        assert_eq!(PyInt::from_f64(f64::NAN), Err(PyNumError::NanToInt));
        let big = PyInt::from_f64(1e300).unwrap();
        assert!(matches!(big, PyInt::Big(_)));
        assert_eq!(big.truediv(&PyInt::from(1i64)).unwrap(), 1e300);
        assert_eq!(big.truediv(&PyInt::from_f64(1e299).unwrap()).unwrap(), 1e300 / 1e299);
        let huge = PyInt::from_big(BigInt::from(1) << 1100usize);
        assert_eq!(huge.truediv(&PyInt::from(1i64)), Err(PyNumError::DivOverflow));
        assert_eq!(huge.to_f64(), Err(PyNumError::IntToFloat));
        // 2^127 is Big, -2^127 is Small
        assert!(matches!(PyInt::from_f64(TWO127_F64).unwrap(), PyInt::Big(_)));
        assert!(matches!(PyInt::from_f64(-TWO127_F64).unwrap(), PyInt::Small(_)));
        // subnormal: 1 / 2^1074 = the smallest subnormal
        let two1074 = PyInt::from_big(BigInt::from(1) << 1074usize);
        assert_eq!(PyInt::from(1i64).truediv(&two1074).unwrap(), f64::from_bits(1));
        // 1 / 2^1075 is a tie between 0 and 2^-1074: rounds to even (0); 3 / 2^1075 rounds to 2 * 2^-1074
        let two1075 = PyInt::from_big(BigInt::from(1) << 1075usize);
        assert_eq!(PyInt::from(1i64).truediv(&two1075).unwrap(), 0.0);
        assert_eq!(PyInt::from(3i64).truediv(&two1075).unwrap(), f64::from_bits(2));
        // (2^1024 - 2^970) / 1 rounds to 2^1024: OverflowError; float() of it too
        let t = p("179769313486231580793728971405303415079934132710037826936173778980444968292764750946649017977587207096330286416692887910946555547851940402630657488671505820681908902000708383676273854845817711531764475730270069855571366959622842914819860834936475292719074168444365510704342711559699508093042880177904174497792");
        assert_eq!(t.truediv(&PyInt::from(1i64)), Err(PyNumError::DivOverflow));
        assert_eq!(t.to_f64(), Err(PyNumError::IntToFloat));
        // ordering across representations
        assert!(PyInt::from_f64(1e300).unwrap() > PyInt::from(i128::MAX));
        assert!(PyInt::from_f64(-1e300).unwrap() < PyInt::from(i128::MIN));
        assert_eq!(PyInt::from(5i64).cmp_f64(5.5), Some(Ordering::Less));
        assert_eq!(PyInt::from(5i64).cmp_f64(5.0), Some(Ordering::Equal));
        assert_eq!(PyInt::from(-6i64).cmp_f64(-5.5), Some(Ordering::Less));
    }
}
