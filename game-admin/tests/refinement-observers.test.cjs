require('./refinement-observers.cases.cjs').cases(require('node:test'),async()=>new(require('./memory-db.cjs').MemoryDB)());
