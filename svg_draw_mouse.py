from svgpathtools import svg2paths, Line, CubicBezier, QuadraticBezier, Arc
import math
from roboid import *

# path 명령어들 전부 저장하는 전역변수
all_paths_commands = []

turtle = Turtle()
SCALE = 25  # 스케일링 값

# 거북이가 처음 바라보는 방향, 오른쪽(3시) 기준 0도
TURTLE_INITIAL_DEG = 0 

# path 끝에서 터틀이 0도가 맞춰지지 않을 때 보정용으로 쓰는 값 (deg)
HEAD_ANGLE_OFFSET = -7

# 각도 함수
def calculate_angle(p1, p2):
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return math.atan2(dy, dx)
# 거리 함수
def calculate_distance(p1, p2):
    dx = p2[0] - p1[0]
    dy = p2[1] - p1[1]
    return math.hypot(dx, dy) / SCALE

# 각도 정규화 함수
def normalize_angle(angle):
    while angle > math.pi:
        angle -= 2 * math.pi
    while angle < -math.pi:
        angle += 2 * math.pi
    return angle

# 두 점이 같은지 tolerance로 비교하여 확인하는 함수
def points_equal(p1, p2, tolerance=0.1):
    return abs(p1[0] - p2[0]) < tolerance and abs(p1[1] - p2[1]) < tolerance
# Path에서 모든 것을 M 또는 L로 변경하는 함수
def convert_path_to_lines(path, bezier_segments=20):
    cmds = []
    if not path :
        return cmds

    start = path[0].start
    cmds.append({'cmd': 'M', 'coords': [start.real, -start.imag]})

    for seg in path:
        if isinstance(seg, Line):
            end = seg.end
            cmds.append({'cmd': 'L', 'coords': [end.real, -end.imag]})
        elif isinstance(seg, (CubicBezier, QuadraticBezier, Arc)):
            # 곡선을 bezier_segments 개의 직선으로 근사
            for i in range(1, bezier_segments + 1):
                t = i / bezier_segments
                # .point(t) 메서드로 t 위치의 점 계산
                p = seg.point(t) 
                cmds.append({'cmd': 'L', 'coords': [p.real, -p.imag]})

    # 닫힌 path면 시작점으로 한 번 더 연결
    if path.isclosed():
        first = cmds[0]['coords']
        last = cmds[-1]['coords']
        if not points_equal(first, last, tolerance=1.0):
            cmds.append({'cmd': 'L', 'coords': first})

    return cmds

# path를 전부 탐색하면서 all_paths_commands에 저장
def load_all_paths(svg_file, bezier_segments=20):
    global all_paths_commands
    paths, _ = svg2paths(svg_file)
    all_paths_commands = []

    for path in paths:
        # 모든 path의 명령어를 M, L로 변환
        c = convert_path_to_lines(path, bezier_segments)
        if c:
            all_paths_commands.append(c)
    return all_paths_commands

# path의 시작점을 튜플 형태로 반환하는 함수
def get_path_start(commands):
    if commands and commands[0]['cmd'] == 'M':
        return tuple(commands[0]['coords'])
    return None

# path의 끝점을 튜플 형태로 반환하는 함수
def get_path_end(commands):
    for cmd in reversed(commands):
        if cmd['cmd'] == 'L':
            return tuple(cmd['coords'])
    # 'L' 명령어가 없으면 점 하나짜리 이므로, 시작점 반환
    return get_path_start(commands)

# path를 역방향으로 뒤집는 함수
def reverse_path_commands(commands):
    if not commands:
        return commands

    coords_list = [cmd['coords'] for cmd in commands]
    coords_list.reverse()

    reversed_cmds = [{'cmd': 'M', 'coords': coords_list[0]}]
    for coord in coords_list[1:]:
        reversed_cmds.append({'cmd': 'L', 'coords': coord})
    return reversed_cmds


# Path의 끝점에서 가장 가까운 path를 찾아서 cmds를 최적화하는 함수
def optimize_path_order(paths_commands):
    if not paths_commands :
        return []
    
    optimized = [paths_commands[0]]
    remaining_indices = list(range(1, len(paths_commands)))

    current_end = get_path_end(paths_commands[0])

    while remaining_indices:
        min_dist = float('inf')
        min_idx = -1
        reverse_path = False

        for i in remaining_indices:
            path_start = get_path_start(paths_commands[i])
            path_end = get_path_end(paths_commands[i])

            dist_to_start = calculate_distance(current_end, path_start)
            dist_to_end = calculate_distance(current_end, path_end)

            if dist_to_start < min_dist:
                min_dist = dist_to_start
                min_idx = i
                reverse_path = False

            if dist_to_end < min_dist:
                min_dist = dist_to_end
                min_idx = i
                reverse_path = True

        if min_idx != -1:
            selected_path = paths_commands[min_idx]
            # 뒤집은 경로가 더 가깝다면, 뒤집어서 optiized에 추가
            if reverse_path:
                selected_path = reverse_path_commands(selected_path)

            optimized.append(selected_path)
            remaining_indices.remove(min_idx) # 넣은 path index는 제거
            current_end = get_path_end(selected_path)
    return optimized

# command에 따라 터틀 움직임 설정 함수
def generate_movement_commands(angle_threshold=5):
    global all_paths_commands

    current_pos = None
    current_heading = 0.0  # 현재 터틀의 각도

    # 이만큼은 항상 빼서 쓰겠다 (deg → rad)
    heading_offset = math.radians(TURTLE_INITIAL_DEG)

    for path_idx, commands in enumerate(all_paths_commands):
        # commands가 비어있거나 M으로 시작하지 않으면 건너뜀
        if not commands or commands[0]['cmd'] != 'M':
            continue
        # deg_sum : 이번 path에서 회전한 각도 절대값의 합
        deg_sum = 0
        # path 안의 점들 뽑기
        points = [tuple(commands[0]['coords'])]
        for c in commands[1:]:
            if c['cmd'] == 'L':
                points.append(tuple(c['coords']))

        if len(points) < 2:
            continue

        path_start = points[0]

        # 이전 path에 끝점에서 이번 path의 시작점으로 이동 (첫 path가 아니고, 현재 위치와 시작점이 다를 때)
        if current_pos != None and not points_equal(current_pos, path_start, tolerance=0.3):
            raw_dir = calculate_angle(current_pos, path_start)
            target_dir = raw_dir - heading_offset

            turn = normalize_angle(target_dir - current_heading)
            turn_deg = math.degrees(turn)

            if abs(turn_deg) > angle_threshold:
                if turn_deg > 0:
                    turtle.turn_left(turn_deg)
                else:
                    turtle.turn_right(abs(turn_deg))
            current_heading = normalize_angle(current_heading + turn)

            dist = calculate_distance(current_pos, path_start)
            if dist > 0.005:
                turtle.move_forward(dist)
            current_pos = path_start
        else:
            current_pos = path_start

        # path 첫 점에서 두 번째 점으로 이동
        raw_first_dir = calculate_angle(points[0], points[1])
        first_dir = raw_first_dir - heading_offset

        turn = normalize_angle(first_dir - current_heading)
        turn_deg = math.degrees(turn)
        deg_sum += abs(turn_deg)
        if abs(turn_deg) > angle_threshold:
            if turn_deg > 0:
                turtle.turn_left(turn_deg)
            else:
                turtle.turn_right(abs(turn_deg))
        current_heading = normalize_angle(current_heading + turn)

        dist = calculate_distance(points[0], points[1])
        
        if dist > 0.005:
            turtle.move_forward(dist)
        current_pos = points[1]

        # path 나머지 점들 순회
        for i in range(1, len(points) - 1):
            p_now = points[i]
            p_next = points[i + 1]

            dist = calculate_distance(p_now, p_next)
            if dist < 0.01:
                current_pos = p_next
                continue

            raw_target_dir = calculate_angle(p_now, p_next)
            target_dir = raw_target_dir - heading_offset

            turn = normalize_angle(target_dir - current_heading)
            turn_deg = math.degrees(turn)
            deg_sum += abs(turn_deg)
            if abs(turn_deg) > angle_threshold:
                if turn_deg > 0:
                    turtle.turn_left(turn_deg)
                else:
                    turtle.turn_right(abs(turn_deg))
            current_heading = normalize_angle(current_heading + turn)

            turtle.move_forward(dist)
            current_pos = p_next

        # 만약 이번 path에서 회전 각도가 360도를 넘으면, 각도 보정 수행   
        if(deg_sum>360):
            end_deg = math.degrees(current_heading) + HEAD_ANGLE_OFFSET
        else:
            end_deg = math.degrees(current_heading)
        # end_deg 만큼 turtle를 회전하여 0도로 맞추기
        if end_deg > 0:
            turtle.turn_right(end_deg)
        else:
            turtle.turn_left(abs(end_deg))
        current_heading = 0.0
        print(f"path : {path_idx} 그리기 완료, 다음 path로 이동합니다.")

if __name__ == "__main__":
    svg_file = "Mouse.svg"
    load_all_paths(svg_file, bezier_segments=5)

    # Path 순서 최적화
    all_paths_commands = optimize_path_order(all_paths_commands)
    generate_movement_commands(angle_threshold=1)