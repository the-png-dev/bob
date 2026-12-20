// Petit shim des éléments de la bibliothèque standard de Rattle que rustc ne connaît pas.
// Utilisé uniquement par le harnais rustc de test sur macOS ; ce n'est pas la build prouvée.

use std::ops::{Add, Div, Mul, Neg, Rem, Sub};

/// Équivalent Rattle de `f64` dont les opérateurs n'exigent pas de preuve « pas de NaN ».
/// En Rust, les opérations IEEE 754 sur `f64` se comportent de la même façon.
#[derive(Clone, Copy, Debug, PartialEq, PartialOrd)]
pub struct MaybeNan<T>(T);

impl MaybeNan<f64> {
    pub fn new(x: f64) -> Self {
        MaybeNan(x)
    }
    pub fn to_bits(self) -> u64 {
        self.0.to_bits()
    }
    pub fn sqrt(self) -> MaybeNan<f64> {
        MaybeNan(self.0.sqrt())
    }
}

impl Add for MaybeNan<f64> {
    type Output = Self;
    fn add(self, o: Self) -> Self {
        MaybeNan(self.0 + o.0)
    }
}
impl Sub for MaybeNan<f64> {
    type Output = Self;
    fn sub(self, o: Self) -> Self {
        MaybeNan(self.0 - o.0)
    }
}
impl Mul for MaybeNan<f64> {
    type Output = Self;
    fn mul(self, o: Self) -> Self {
        MaybeNan(self.0 * o.0)
    }
}
impl Div for MaybeNan<f64> {
    type Output = Self;
    fn div(self, o: Self) -> Self {
        MaybeNan(self.0 / o.0)
    }
}
impl Rem for MaybeNan<f64> {
    type Output = Self;
    fn rem(self, o: Self) -> Self {
        MaybeNan(self.0 % o.0)
    }
}
impl Neg for MaybeNan<f64> {
    type Output = Self;
    fn neg(self) -> Self {
        MaybeNan(-self.0)
    }
}

/// `std::num::casts::FloatCast::cast` de Rattle : cast saturant, NaN -> 0,
/// exactement la sémantique de `as` en Rust.
pub trait FloatCast<T> {
    fn cast(self) -> T;
}
impl FloatCast<i64> for f64 {
    fn cast(self) -> i64 {
        self as i64
    }
}
impl FloatCast<usize> for f64 {
    fn cast(self) -> usize {
        self as usize
    }
}
impl FloatCast<f32> for f64 {
    fn cast(self) -> f32 {
        self as f32
    }
}

/// `core::panicking::abort_at` de Rattle, utilisé quand l'écriture sur stdout/stderr échoue.
pub fn abort_at(msg: &str, _: &[u8]) -> ! {
    let _ = std::io::Write::write_all(&mut std::io::stderr(), msg.as_bytes());
    std::process::abort()
}

/// Marqueur Rattle « sans précondition » ; satisfait par tout type ici.
pub trait Unconditional {}
impl<T> Unconditional for T {}

impl crate::at::StrSpan for String {
    #[inline(always)]
    fn span(&self, lo: usize, hi: usize) -> &str {
        match self.get(lo..hi) {
            Some(x) => x,
            None => panic!("index out of range"),
        }
    }
}
