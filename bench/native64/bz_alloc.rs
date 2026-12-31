// Single-threaded measurement executable only. No instrumentation in the library.
use razryad::BigInt;
use std::alloc::{GlobalAlloc, Layout, System};
use std::io::{self, BufRead};
use std::sync::atomic::{AtomicBool, AtomicUsize, Ordering::Relaxed};

static ACTIVE: AtomicBool = AtomicBool::new(false);
static CALLS: AtomicUsize = AtomicUsize::new(0);
static TOTAL: AtomicUsize = AtomicUsize::new(0);
static LIVE: AtomicUsize = AtomicUsize::new(0);
static PEAK: AtomicUsize = AtomicUsize::new(0);

struct Meter;
#[global_allocator]
static ALLOCATOR: Meter = Meter;

fn record(size: usize) {
    CALLS.fetch_add(1, Relaxed);
    TOTAL.fetch_add(size, Relaxed);
    PEAK.fetch_max(LIVE.fetch_add(size, Relaxed) + size, Relaxed);
}

// SAFETY: all pointers and layouts are forwarded unchanged to System.
// Counters do not allocate. A successful realloc replaces its old request.
unsafe impl GlobalAlloc for Meter {
    unsafe fn alloc(&self, layout: Layout) -> *mut u8 {
        let p = unsafe { System.alloc(layout) };
        if !p.is_null() && ACTIVE.load(Relaxed) {
            record(layout.size());
        }
        p
    }

    unsafe fn dealloc(&self, p: *mut u8, layout: Layout) {
        if ACTIVE.load(Relaxed) {
            LIVE.fetch_sub(layout.size(), Relaxed);
        }
        unsafe { System.dealloc(p, layout) }
    }

    unsafe fn realloc(&self, p: *mut u8, layout: Layout, size: usize) -> *mut u8 {
        let next = unsafe { System.realloc(p, layout, size) };
        if !next.is_null() && ACTIVE.load(Relaxed) {
            LIVE.fetch_sub(layout.size(), Relaxed);
            record(size);
        }
        next
    }
}

fn main() {
    for line in io::stdin().lock().lines() {
        let line = line.unwrap();
        let mut fields = line.split_whitespace();
        let a: BigInt = fields.next().unwrap().parse().unwrap();
        let b: BigInt = fields.next().unwrap().parse().unwrap();
        CALLS.store(0, Relaxed);
        TOTAL.store(0, Relaxed);
        PEAK.store(0, Relaxed);
        ACTIVE.store(true, Relaxed);
        let result = a.divrem(&b).unwrap();
        ACTIVE.store(false, Relaxed);
        println!("{} {} {} {} {}", CALLS.load(Relaxed), TOTAL.load(Relaxed),
                 PEAK.load(Relaxed), result.0, result.1);
        ACTIVE.store(true, Relaxed);
        drop(result);
        ACTIVE.store(false, Relaxed);
        assert_eq!(LIVE.load(Relaxed), 0);
    }
}
