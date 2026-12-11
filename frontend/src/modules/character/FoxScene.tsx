import { Canvas, useFrame, useLoader } from '@react-three/fiber'
import { useEffect, useMemo, useRef } from 'react'
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import type { MoodState } from './types'

const animationClip: Record<MoodState, string> = {
  joy: 'jump',
  surprise: 'call',
  sleepy: 'sleep',
  calm: 'idle_alt',
}

function Fox({ animation }: { animation: MoodState }) {
  const gltf = useLoader(GLTFLoader, '/models/animal_fox.glb')
  const mixer = useMemo(() => new THREE.AnimationMixer(gltf.scene), [gltf.scene])
  const activeAction = useRef<THREE.AnimationAction | null>(null)
  const scaleAndOffset = useMemo(() => {
    const bounds = new THREE.Box3().setFromObject(gltf.scene)
    const height = Math.max(bounds.max.y - bounds.min.y, 0.1)
    const scale = 1.7 / height
    return { scale, y: -0.76 - bounds.min.y * scale }
  }, [gltf.scene])

  useEffect(() => {
    const clip = gltf.animations.find((item) => item.name === animationClip[animation])
    if (!clip) return
    const nextAction = mixer.clipAction(clip)
    if (activeAction.current === nextAction) return
    nextAction.reset().fadeIn(0.25).play()
    activeAction.current?.crossFadeTo(nextAction, 0.25, true)
    activeAction.current = nextAction
  }, [animation, gltf.animations, mixer])

  useEffect(() => () => {
    mixer.stopAllAction()
    activeAction.current = null
  }, [mixer])
  useFrame((_, delta) => mixer.update(delta))

  return (
    <group position={[0, scaleAndOffset.y, 0]} scale={scaleAndOffset.scale}>
      <primitive object={gltf.scene} />
    </group>
  )
}

export function FoxScene({ mood, animation }: { mood: MoodState; animation: MoodState }) {
  const sceneColors: Record<MoodState, string> = {
    joy: '#eee4ca', surprise: '#ece1d4', sleepy: '#dce1dc', calm: '#e9dfcb',
  }
  return (
    <Canvas camera={{ position: [0, 0.95, 4], fov: 36 }} dpr={[1, 1.5]} shadows={false}>
      <color attach="background" args={[sceneColors[mood]]} />
      <ambientLight intensity={2.2} />
      <directionalLight position={[3, 5, 4]} intensity={2.3} />
      <Fox animation={animation} />
      <mesh rotation={[-Math.PI / 2, 0, 0]} position={[0, -0.78, 0]} receiveShadow>
        <circleGeometry args={[1.8, 36]} />
        <meshStandardMaterial color="#d7c7a8" roughness={1} />
      </mesh>
    </Canvas>
  )
}
