//! Standalone single-thread probe. No allocator replacement in the library.
use razryad::BigInt;
use std::alloc::{GlobalAlloc, Layout, System};
use std::io::{self, BufRead};
use std::sync::atomic::{AtomicUsize, Ordering::Relaxed};

static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);
static CALLS: AtomicUsize = AtomicUsize::new(0);
struct Meter;

fn record(size: usize) {
    CALLS.fetch_add(1, Relaxed);
    PEAK.fetch_max(LIVE.fetch_add(size, Relaxed) + size, Relaxed);
}

// SAFETY: forward each pointer, layout and size unmodified to System.
// Only update counters after successful allocations; never allocate in callbacks.
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(layout) };
        if !p.is_null() {
            record(layout.size());
        }
        p
    }
    unsafe fn alloc_zeroed(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc_zeroed(layout) };
        if !p.is_null() {
            record(layout.size());
        }
        p
    }
    unsafe fn dealloc(&self, ptr: *mut u8, layout: Layout) {
        LIVE.fetch_sub(layout.size(), Relaxed);
        unsafe { System.dealloc(ptr, layout) }
    }
    unsafe fn realloc(&self, ptr: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let p = unsafe { System.realloc(ptr, layout, size) };
        if !p.is_null() {
            LIVE.fetch_sub(layout.size(), Relaxed);
            record(size);
        }
        p
    }
}

#[global_allocator]
static ALLOC: Meter = Meter;

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut tokens = line.split_whitespace();
        let op = tokens.next().unwrap();
        let a = BigInt::parse(tokens.next().unwrap()).unwrap();
        let b = BigInt::parse(tokens.next().unwrap()).unwrap();
        let base = LIVE.load(Relaxed);
        CALLS.store(0, Relaxed);
        PEAK.store(base, Relaxed);
        let result = match op {
            "gcd" => a.gcd(&b),
            "lcm" => a.lcm(&b),
            _ => panic!("unsupported operation"),
        };
        let calls = CALLS.load(Relaxed);
        let extra = PEAK.load(Relaxed) - base;
        println!("{calls} {extra} {result}");
    }
}
