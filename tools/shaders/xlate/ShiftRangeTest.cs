using Ryujinx.Graphics.Shader;
using Ryujinx.Graphics.Shader.IntermediateRepresentation;
using Ryujinx.Graphics.Shader.Translation;
using Ryujinx.Graphics.Shader.Translation.Optimizations;
using System;
using System.Buffers.Binary;
using System.Collections.Generic;
using System.Text.Json.Nodes;
using System.Text.RegularExpressions;
using static Ryujinx.Graphics.Shader.IntermediateRepresentation.OperandHelper;

static class ShiftRangeTest
{
    const ulong Always = 7UL << 12;
    const ulong NoWriteBarrier = 7UL << 46;
    const ulong NoPredicateOut = 7UL << 17;
    const ulong Rz = 0xff;
    const ulong U32 = 3UL << 9;
    const ulong Right = 1UL << 12;
    const ulong High = 1UL << 16;

    public static int Run()
    {
        return Translation() | Rules();
    }

    static int Translation()
    {
        const int headerSize = 0x80;
        byte[] code = new byte[headerSize + 9 * 16];
        BinaryPrimitives.WriteInt32LittleEndian(code, (int)ShaderStage.Fragment << 10);
        BinaryPrimitives.WriteInt32LittleEndian(code.AsSpan(0x48), 1);

        int n = 0;
        Emit(Always | 0xa02 | (2UL << 16) | (3UL << 54), NoWriteBarrier | (0xfUL << 8));
        Emit(Always | 0x802 | (3UL << 16) | (5UL << 32), NoWriteBarrier | (0xfUL << 8));
        Emit(Lop3Imm(1, 2, 0x1f), NoWriteBarrier | NoPredicateOut | Rz | (0xc0UL << 8));
        Emit(Shf(4, Rz, 1), NoWriteBarrier | 3 | U32 | High);
        Emit(Shf(5, 3, 1), NoWriteBarrier | Rz | U32 | Right);
        Emit(Lop3Imm(6, 2, 0x3f), NoWriteBarrier | NoPredicateOut | Rz | (0xc0UL << 8));
        Emit(Shf(7, Rz, 6), NoWriteBarrier | 3 | U32 | High);
        Emit(Always | 0x212 | (0UL << 16) | (4UL << 24) | (5UL << 32), NoWriteBarrier | NoPredicateOut | 7 | (0xfeUL << 8));
        Emit(Always | 0x94d, NoWriteBarrier | (7UL << 23));

        var accessor = new Accessor(code, new JsonObject { ["stage"] = "ps" }, null) { Glsl = true };
        var options = new TranslationOptions(TargetLanguage.Glsl, TargetApi.OpenGL, TranslationFlags.Ampere);
        string glsl = Translator.CreateContext(0, accessor, options).Translate().Code;

        int mins = Regex.Matches(glsl, @"\bmin\(").Count;
        int selects = Regex.Matches(glsl, @"\?").Count;
        bool left = Regex.IsMatch(glsl, @"\b5 << temp_\d+\b");
        bool right = Regex.IsMatch(glsl, @"\b5u? >> temp_\d+\b");

        if (mins != 1 || selects != 1 || !left || !right)
        {
            Console.Error.WriteLine($"shift-range: {mins} min, {selects} select, left {left}, right {right}\n{glsl}");
            return 1;
        }

        Console.WriteLine("shift-range: SHF with a shift of 0..31 and a zero word passed");
        return 0;

        static ulong Lop3Imm(ulong rd, ulong ra, uint imm) => Always | 0x812 | (rd << 16) | (ra << 24) | ((ulong)imm << 32);

        static ulong Shf(ulong rd, ulong ra, ulong rb) => Always | 0x219 | (rd << 16) | (ra << 24) | (rb << 32);

        void Emit(ulong low, ulong high)
        {
            int offset = headerSize + n++ * 16;
            BinaryPrimitives.WriteUInt64LittleEndian(code.AsSpan(offset), low);
            BinaryPrimitives.WriteUInt64LittleEndian(code.AsSpan(offset + 8), high);
        }
    }

    sealed class Values
    {
        public readonly Random Rng = new(20261230);
        public readonly Dictionary<Operand, int> Of = new();

        public int Get(Operand o) => o.Type == OperandType.Constant ? o.Value : Of[o];

        public Operand Leaf()
        {
            Operand v = Local();
            Of[v] = Rng.Next(4) switch
            {
                0 => 0,
                1 => Rng.Next(64),
                2 => -1,
                _ => Rng.Next() ^ (Rng.Next() << 16),
            };

            return v;
        }

        public Operand Op(Instruction inst, params Operand[] sources)
        {
            Operand d = Local();
            _ = new Operation(inst, d, sources);
            Of[d] = Eval(inst, sources);

            return d;
        }

        int Eval(Instruction inst, Operand[] s)
        {
            int a = Get(s[0]);
            int b = s.Length > 1 ? Get(s[1]) : 0;

            return inst switch
            {
                Instruction.BitwiseAnd => a & b,
                Instruction.MinimumU32 => (int)Math.Min((uint)a, (uint)b),
                Instruction.ShiftRightU32 => (uint)b >= 32 ? 0 : (int)((uint)a >> b),
                Instruction.ShiftRightS32 => a >> (int)Math.Min((uint)b, 31u),
                Instruction.ShiftLeft => (uint)b >= 32 ? 0 : a << b,
                Instruction.CompareLessU32 => (uint)a < (uint)b ? IrConsts.True : IrConsts.False,
                Instruction.CompareEqual => a == b ? IrConsts.True : IrConsts.False,
                Instruction.ConditionalSelect => a != 0 ? b : Get(s[2]),
                _ => throw new InvalidOperationException(inst.ToString()),
            };
        }
    }

    static Operand Amount(Values v)
    {
        Operand x = v.Leaf();
        int[] masks = { 31, 63, 15, 1, 0x7fffffff, v.Rng.Next() };

        return v.Rng.Next(4) switch
        {
            0 => v.Op(Instruction.BitwiseAnd, x, Const(masks[v.Rng.Next(masks.Length)])),
            1 => v.Op(Instruction.ShiftRightU32, x, Const(v.Rng.Next(40))),
            2 => v.Op(Instruction.MinimumU32, v.Op(Instruction.BitwiseAnd, x, Const(masks[v.Rng.Next(masks.Length)])), Const(v.Rng.Next(64))),
            _ => x,
        };
    }

    static int Rules()
    {
        var v = new Values();
        int wrong = 0, folded = 0;
        Instruction[] shifts = { Instruction.ShiftLeft, Instruction.ShiftRightU32, Instruction.ShiftRightS32 };

        for (int trial = 0; trial < 20000; trial++)
        {
            Operand s = Amount(v);
            Operand a = v.Rng.Next(3) == 0 ? Const(v.Rng.Next(8)) : v.Leaf();
            Operand top = v.Rng.Next(6) switch
            {
                0 => v.Op(Instruction.MinimumU32, s, Const(v.Rng.Next(2) == 0 ? 32 : v.Rng.Next(70))),
                1 => v.Op(Instruction.MinimumU32, Const(v.Rng.Next(70)), s),
                2 => v.Op(Instruction.CompareLessU32, s, Const(v.Rng.Next(2) == 0 ? 32 : v.Rng.Next(70))),
                3 => v.Op(Instruction.ConditionalSelect, v.Op(Instruction.CompareEqual, s, Const(0)), a, v.Op(shifts[v.Rng.Next(3)], a, s)),
                4 => v.Op(shifts[v.Rng.Next(3)], Const(0), s),
                _ => v.Op(Instruction.ConditionalSelect, v.Op(Instruction.CompareLessU32, s, Const(32)), a, Const(v.Get(a))),
            };

            var op = (Operation)top.AsgOp;
            int want = v.Of[top];
            Simplification.RunPass(op);

            if (op.Inst != Instruction.Copy)
            {
                continue;
            }

            folded++;
            int got = v.Get(op.GetSource(0));

            if (got != want && wrong++ < 10)
            {
                Console.Error.WriteLine($"shift-range: trial {trial} gives {got}, not {want}");
            }
        }

        Console.WriteLine($"shift-range: 20000 random cases, {folded} simplified, {wrong} wrong");

        return wrong == 0 && folded > 5000 ? 0 : 1;
    }
}
