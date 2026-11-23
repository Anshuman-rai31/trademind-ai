import { useRef, useMemo } from "react";
import { Canvas, useFrame } from "@react-three/fiber";
import { motion } from "framer-motion";
import * as THREE from "three";

/** 3D helix of slats — each slat is a time step, one gold slat is "now". */

function Slat({ index, total, isGold }: { index: number; total: number; isGold: boolean }) {
  const ref = useRef<THREE.Mesh>(null);
  const t = index / total;
  const angle = t * Math.PI * 4; // 2 full turns
  const radius = 2.5;
  const y = (t - 0.5) * 8;

  useFrame((state) => {
    if (ref.current) {
      ref.current.rotation.x = state.clock.elapsedTime * 0.15 + angle;
    }
  });

  const x = Math.cos(angle) * radius;
  const z = Math.sin(angle) * radius;

  return (
    <mesh ref={ref} position={[x, y, z]}>
      <boxGeometry args={[1.8, 0.12, 0.06]} />
      <meshStandardMaterial
        color={isGold ? "#D9B45A" : "#2A2A2A"}
        emissive={isGold ? "#D9B45A" : "#000000"}
        emissiveIntensity={isGold ? 0.3 : 0}
        metalness={0.4}
        roughness={0.6}
      />
    </mesh>
  );
}

function HelixScene() {
  const slats = useMemo(() => {
    const total = 80;
    return Array.from({ length: total }, (_, i) => ({
      index: i,
      total,
      isGold: i === Math.floor(total * 0.72), // "now" slat
    }));
  }, []);

  return (
    <>
      <ambientLight intensity={0.4} />
      <pointLight position={[5, 5, 5]} intensity={0.6} />
      <pointLight position={[-5, -5, 5]} intensity={0.3} color="#D9B45A" />
      {slats.map((s) => (
        <Slat key={s.index} {...s} />
      ))}
    </>
  );
}

export default function Helix() {
  return (
    <div className="h-[60vh] w-full">
      <Canvas camera={{ position: [0, 0, 8], fov: 50 }}>
        <HelixScene />
      </Canvas>
    </div>
  );
}
