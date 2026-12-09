//// P-256 ECDSA verify (secp256r1, as used by passkeys / WebAuthn), plain Aiken.
//// Jacobian coordinates, Shamir's trick with a precomputed affine G+Q. Aiken v1.1.21 has no exp_mod_integer,
//// so the two inversions are Fermat square-and-multiply over the exponent's bits.
//// Inputs: pk = qx || qy (64 bytes), h = 32-byte message hash, sig = r || s (64 bytes). Any s in [1, n-1] accepted (EIP-7951 / WebAuthn).

use aiken/builtin.{
  bytearray_to_integer, integer_to_bytearray, length_of_bytearray, mod_integer,
  read_bit, slice_bytearray, un_b_data,
}

const p = 115792089210356248762697446949407573530086143415290314195533631308867097853951

const n = 115792089210356248762697446949407573529996955224135760342422259061068512044369

const gx = 48439561293906451759052585252797914202762949526041747995844080717082404635286

const gy = 36134250956749795798585127919587881956611106672985015071877198253568414405109

fn md(x: Int) -> Int {
  mod_integer(x, p)
}

// x^e mod m for a constant 256-bit exponent given as 32 big-endian bytes, left to right.
fn pow_bits(x: Int, acc: Int, eb: ByteArray, i: Int, m: Int) -> Int {
  if i < 0 {
    acc
  } else {
    let sq = mod_integer(acc * acc, m)
    if read_bit(eb, i) {
      pow_bits(x, mod_integer(sq * x, m), eb, i - 1, m)
    } else {
      pow_bits(x, sq, eb, i - 1, m)
    }
  }
}

fn ladder(
  i: Int,
  x: Int,
  y: Int,
  z: Int,
  u1: ByteArray,
  u2: ByteArray,
  qx: Int,
  qy: Int,
  gqx: Int,
  gqy: Int,
  r: Int,
) -> Bool {
  if i < 0 {
    if z == 0 {
      False
    } else {
      let zz = md(z * z)
      md(x - r * zz) == 0 || r + n < p && md(x - ( r + n ) * zz) == 0
    }
  } else {
    // doubling (a = -3)
    let d = md(z * z)
    let g = md(y * y)
    let be = md(x * g)
    let a = md(3 * ( x - d ) * ( x + d ))
    let x1 = md(a * a - 8 * be)
    let z1 = md(( y + z ) * ( y + z ) - g - d)
    let y1 = md(a * ( 4 * be - x1 ) - 8 * g * g)
    let b1 = read_bit(u1, i)
    let b2 = read_bit(u2, i)
    if b1 || b2 {
      let x2 =
        if b1 {
          if b2 {
            gqx
          } else {
            gx
          }
        } else {
          qx
        }
      let y2 =
        if b1 {
          if b2 {
            gqy
          } else {
            gy
          }
        } else {
          qy
        }
      if z1 == 0 {
        ladder(i - 1, x2, y2, 1, u1, u2, qx, qy, gqx, gqy, r)
      } else {
        // mixed addition
        let zs = md(z1 * z1)
        let hh0 = md(x2 * zs - x1)
        let hh = md(hh0 * hh0)
        let ii = 4 * hh
        let j = md(hh0 * ii)
        let rr = 2 * ( y2 * z1 * zs - y1 )
        let v = md(x1 * ii)
        let x3 = md(rr * rr - j - 2 * v)
        let y3 = md(rr * ( v - x3 ) - 2 * y1 * j)
        let z3 = md(( z1 + hh0 ) * ( z1 + hh0 ) - zs - hh)
        ladder(i - 1, x3, y3, z3, u1, u2, qx, qy, gqx, gqy, r)
      }
    } else {
      ladder(i - 1, x1, y1, z1, u1, u2, qx, qy, gqx, gqy, r)
    }
  }
}

pub fn verify(pk_data: Data, h_data: Data, sig_data: Data) -> Bool {
  let pk = un_b_data(pk_data)
  let h = un_b_data(h_data)
  let sig = un_b_data(sig_data)
  if length_of_bytearray(pk) == 64 && length_of_bytearray(sig) == 64 && length_of_bytearray(h) == 32 {
    let qx = bytearray_to_integer(True, slice_bytearray(0, 32, pk))
    let qy = bytearray_to_integer(True, slice_bytearray(32, 32, pk))
    let r = bytearray_to_integer(True, slice_bytearray(0, 32, sig))
    let s = bytearray_to_integer(True, slice_bytearray(32, 32, sig))
    if 0 < r && r < n && 0 < s && s < n && qx < p && qy < p && md(qy * qy - ( qx * qx * qx - 3 * qx + 41058363725152142129326129780047268409114441015993725554835256314039467401291 )) == 0 {
      let w = pow_bits(s, 1, #"ffffffff00000000ffffffffffffffffbce6faada7179e84f3b9cac2fc63254f", 255, n)
      let e = bytearray_to_integer(True, h)
      let u1 = integer_to_bytearray(True, 32, mod_integer(e * w, n))
      let u2 = integer_to_bytearray(True, 32, mod_integer(r * w, n))
      // G + Q in affine (one mixed addition from G, one inversion)
      let hh0 = md(qx - gx)
      let hh = md(hh0 * hh0)
      let ii = 4 * hh
      let j = md(hh0 * ii)
      let rr = 2 * ( qy - gy )
      let v = md(gx * ii)
      let x3 = md(rr * rr - j - 2 * v)
      let y3 = md(rr * ( v - x3 ) - 2 * gy * j)
      let z3 = md(( 1 + hh0 ) * ( 1 + hh0 ) - 1 - hh)
      let zi = pow_bits(z3, 1, #"ffffffff00000001000000000000000000000000fffffffffffffffffffffffd", 255, p)
      let zi2 = md(zi * zi)
      ladder(255, 0, 1, 0, u1, u2, qx, qy, md(x3 * zi2), md(y3 * md(zi2 * zi)), r)
    } else {
      False
    }
  } else {
    False
  }
}
