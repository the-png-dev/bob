macro_rules! cat {
    ($($piece:expr),* $(,)?) => {{
        #[allow(unused_imports)]
        use crate::text::Piece as _;
        let mut out = String::new();
        $( ($piece).put_to(&mut out); )*
        out
    }};
}

macro_rules! put {
    ($out:expr, $($piece:expr),* $(,)?) => {{
        #[allow(unused_imports)]
        use crate::text::Piece as _;
        let out: &mut String = &mut $out;
        $( ($piece).put_to(out); )*
    }};
}

#[path = "rattle_shim.rs"]
mod rattle_shim;
#[path = "src/at.rt"]
mod at;
#[path = "src/conv.rt"]
mod conv;
#[path = "src/cli.rt"]
mod cli;
#[path = "src/csg.rt"]
mod csg;
#[path = "src/export.rt"]
mod export;
#[path = "src/gltf.rt"]
mod gltf;
#[path = "src/lang.rt"]
mod lang;
#[path = "src/math.rt"]
mod math;
#[path = "src/mesh.rt"]
mod mesh;
#[path = "src/ops.rt"]
mod ops;
#[path = "src/real.rt"]
mod real;
#[path = "src/render.rt"]
mod render;
#[path = "src/text.rt"]
mod text;

fn main() {
    cli::run();
}
