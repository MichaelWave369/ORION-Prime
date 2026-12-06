//! Pure bounded witness dependency analysis over one ASCII record.
use std::io::{self, Read};

const MAX_BYTES: u64 = 1450;
const MAX_NODES: usize = 64;
const MAX_WITNESSES: usize = 12;

struct Graph {
    parents: Vec<u64>,
    witnesses: Vec<usize>,
}

fn uint(field: &str) -> Option<u64> {
    if field.is_empty()
        || field.len() > 20
        || (field.len() > 1 && field.starts_with('0'))
        || !field.bytes().all(|b| b.is_ascii_digit())
    {
        return None;
    }
    field.parse().ok()
}

fn parse(raw: &[u8]) -> Option<Graph> {
    if raw.len() as u64 > MAX_BYTES || !raw.is_ascii() {
        return None;
    }
    let mut fields = std::str::from_utf8(raw).ok()?.strip_suffix('\n')?.split(' ');
    if fields.next()? != "ORION_WITNESS_GRAPH_V1" {
        return None;
    }
    let n = uint(fields.next()?)?;
    let w = uint(fields.next()?)?;
    if n > MAX_NODES as u64 || w > MAX_WITNESSES as u64 {
        return None;
    }
    let mut parents = Vec::with_capacity(n as usize);
    for _ in 0..n {
        let mask = uint(fields.next()?)?;
        if n < 64 && mask >= 1 << n {
            return None;
        }
        parents.push(mask);
    }
    let mut witnesses = Vec::with_capacity(w as usize);
    for _ in 0..w {
        let node = uint(fields.next()?)?;
        if node >= n {
            return None;
        }
        witnesses.push(node as usize);
    }
    if fields.next().is_some() {
        return None;
    }
    Some(Graph { parents, witnesses })
}

fn visit(node: usize, visiting: u64, parents: &[u64], closure: &mut [u64]) -> Result<u64, ()> {
    let own = 1u64 << node;
    if visiting & own != 0 {
        return Err(());
    }
    if closure[node] != 0 {
        return Ok(closure[node]);
    }
    let mut found = own;
    let mut bits = parents[node];
    while bits != 0 {
        let parent = bits.trailing_zeros() as usize;
        bits &= bits - 1;
        found |= visit(parent, visiting | own, parents, closure)?;
    }
    closure[node] = found;
    Ok(found)
}

fn list(values: &[u64]) -> String {
    if values.is_empty() {
        "-".into()
    } else {
        values.iter().map(u64::to_string).collect::<Vec<_>>().join(",")
    }
}

fn run(graph: &Graph) -> Result<String, ()> {
    let mut closure = vec![0; graph.parents.len()];
    for node in 0..graph.parents.len() {
        visit(node, 0, &graph.parents, &mut closure)?;
    }
    let selected: Vec<_> = graph.witnesses.iter().map(|&node| closure[node]).collect();
    let mut pairs = Vec::new();
    for i in 0..selected.len() {
        for j in i + 1..selected.len() {
            if selected[i] & selected[j] != 0 {
                pairs.push(format!("{i}:{j}"));
            }
        }
    }
    let pair_field = if pairs.is_empty() { "-".into() } else { pairs.join(",") };
    Ok(format!("VALID 1 0 ok {} {} {}", list(&closure), list(&selected), pair_field))
}

fn main() {
    let mut raw = Vec::new();
    if io::stdin().take(MAX_BYTES + 1).read_to_end(&mut raw).is_ok() {
        if let Some(graph) = parse(&raw) {
            match run(&graph) {
                Ok(record) => println!("{record}"),
                Err(()) => println!("REFUSED 1 0 cycle - - -"),
            }
            return;
        }
    }
    println!("REFUSED 1 0 invalid_input - - -");
    std::process::exit(2);
}
