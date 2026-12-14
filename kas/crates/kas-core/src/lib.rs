//! kas-core: data model, I/O, geometry, exact validator, safety post-processing, fallback.
pub mod fallback;
pub mod geom;
pub mod io;
pub mod model;
pub mod safety;
pub mod validate;

pub use model::*;
