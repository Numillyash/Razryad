const fs = require('fs');
const {RP2040} = require(process.env.RP2040JS || 'rp2040js');
const chip = new RP2040();
chip.flash.set(fs.readFileSync(process.argv[2]));
chip.core.PC = 0x10000000;
chip.core.SP = 0x20041000;
let stop = -1, count = 0, low = chip.core.SP;
chip.onBreak = code => {stop = code};
const marker = parseInt(process.argv[3], 16);
const stamps = [];
while (stop < 0 && count < (marker ? 2000000000 : 100000000)) {
    if (chip.core.PC === marker) stamps.push(count);
    chip.core.executeInstruction();
    low = Math.min(low, chip.core.SP);
    count++;
}
if (stop !== 42) throw Error('missing test breakpoint');
console.log(JSON.stringify({status:chip.core.registers[0],instructions:count,stack:0x20041000-low,stamps}));
