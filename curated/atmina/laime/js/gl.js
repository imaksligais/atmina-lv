// Mazi WebGL2 palīgi. Visi skripti ir parasti faili bez moduļiem, lai lapa atveras arī no diska.
(function () {
  'use strict';
  const LL = (window.LL = window.LL || {});

  LL.makeGL = function (canvas) {
    const gl = canvas.getContext('webgl2', {
      alpha: false, antialias: false, depth: false, stencil: false,
      powerPreference: 'high-performance', preserveDrawingBuffer: false,
    });
    if (!gl) return null;
    const full = gl.getExtension('EXT_color_buffer_float');
    const half = gl.getExtension('EXT_color_buffer_half_float');
    if (!full && !half) return null;
    gl.getExtension('OES_texture_float_linear');
    return gl;
  };

  LL.program = function (gl, vs, fs, name) {
    const p = gl.createProgram();
    const add = (type, src) => {
      const s = gl.createShader(type);
      gl.shaderSource(s, src);
      gl.compileShader(s);
      gl.attachShader(p, s);
      return s;
    };
    const v = add(gl.VERTEX_SHADER, vs), f = add(gl.FRAGMENT_SHADER, fs);
    gl.linkProgram(p);
    let u = null;
    const par = gl.getExtension('KHR_parallel_shader_compile');
    return {
      name,
      done() { return !par || gl.getProgramParameter(p, par.COMPLETION_STATUS_KHR); },
      // Statusu prasa tikai lietošanas brīdī, lai pārlūks var kompilēt paralēli.
      use() {
        if (!u) {
          if (!gl.getProgramParameter(p, gl.LINK_STATUS)) {
            throw new Error(name + ': ' + (gl.getShaderInfoLog(v) || '') + (gl.getShaderInfoLog(f) || '') + (gl.getProgramInfoLog(p) || ''));
          }
          u = {};
          const n = gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS);
          for (let i = 0; i < n; i++) {
            const a = gl.getActiveUniform(p, i);
            u[a.name.replace('[0]', '')] = gl.getUniformLocation(p, a.name);
          }
        }
        gl.useProgram(p);
        return u;
      },
    };
  };

  LL.tex2D = function (gl, w, h, internal, format, type, filter, data) {
    const t = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.texImage2D(gl.TEXTURE_2D, 0, internal, w, h, 0, format, type, data || null);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filter);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return t;
  };

  LL.target = function (gl, w, h, internal, format, filter, withDepth) {
    const tex = LL.tex2D(gl, w, h, internal, format, gl.HALF_FLOAT, filter);
    const fbo = gl.createFramebuffer();
    gl.bindFramebuffer(gl.FRAMEBUFFER, fbo);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, tex, 0);
    let rb = null;
    if (withDepth) {
      rb = gl.createRenderbuffer();
      gl.bindRenderbuffer(gl.RENDERBUFFER, rb);
      gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT24, w, h);
      gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, rb);
    }
    gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT);
    return {
      tex, fbo, w, h,
      free() { gl.deleteTexture(tex); gl.deleteFramebuffer(fbo); if (rb) gl.deleteRenderbuffer(rb); },
    };
  };

  LL.pingpong = function (gl, w, h, internal, format, filter) {
    let a = LL.target(gl, w, h, internal, format, filter), b = LL.target(gl, w, h, internal, format, filter);
    return {
      w, h,
      get read() { return a; }, get write() { return b; },
      swap() { const t = a; a = b; b = t; },
      free() { a.free(); b.free(); },
    };
  };

  LL.rng = function (seed) {
    let a = seed >>> 0;
    return function () {
      a = (a + 0x6d2b79f5) >>> 0;
      let t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1);
      t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  };
})();
