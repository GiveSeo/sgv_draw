# SVG -> Turtle 동작 원리
이 코드는 SVG 파일의 Path 데이터를 분석하여, 로봇 또는 터틀 객체가 실제로 이동할 수 있는 직선 명령으로 변환하는 코드입니다.

turtle의 시작위치는 오른쪽(동쪽)을 바라보게 두면 됩니다.
이 코드는 총 3단계로 동작합니다.
1. svg2paths() 함수를 이용하여 SVG 파일 내의 <path>를 svgpathtools에서 정의한 Path 리스트 형태로 파싱하여 가져옵니다.
   Path 예시 구조는 다음과 같습니다.
```python
Path(
    Line(start=(10+10j), end=(60+10j)), # start = (10 + 10j)는 시작점이 (10,10)이라는 뜻입니다.
    QuadraticBezier(start=(60+10j), control=(80+30j), end=(60+60j)),
    CubicBezier(start=(60+60j), control1=(50+70j), control2=(30+70j), end=(10+60j)),
    Arc(start=(10+60j), radius=(20+20j), rotation=0.0, large_arc=False, sweep=True, end=(10+10j))
)
```
각 Line, CubicBeizer, QuadraticBeizer, Arc 객체를 순회하며, 시작점과 끝점 좌표를 추출합니다.
이때, (CubicBezier, QuadraticBezier, Arc) 객체들은 beizer_segments의 직선 갯수로 근사합니다.
그렇게 하여 모든 점을 다음과 같은 형태(cmd)로
```python
{'cmd': 'M', 'coords': [x, y]}
``` 
형태로 저장합니다.
이후 path당 cmd 리스트를 만들어, cmds 리스트를 all_paths_commands 리스트에 저장합니다.  
<br>
2. 생성된 all_paths_commands 리스트에서 총 이동거리를 최소화 하도록 path의 순서를 최적화합니다.
   첫번째 path를 기준으로 첫 path의 끝점을 저장한 뒤, all_paths_commands 리스트에서 첫 path의 끝점과 나머지 path의 첫점과 끝점 중 가장 가까운 거리인 path를 고른 후, 그 path를 제외하고 정방향 혹은 역방향 중 가까운 방향으로 추가합니다.
   이러한 방식으로 모든 path를 순회하며 최적화 된 path 순서를 생성합니다.  
   <br>
3. generate_movement_commands 함수에서 최적화 된 path list를 순회하면서 터틀을 실행합니다. 
   이때 첫 path는 현재 위치에서 바로 그리며, 이후 path는 이전 path의 끝 점에서 시작점까지 이동 후 그리기를 시작합니다. 터틀 이동 시, 터틀의 각도를 current_heading에 저장하여, path가 끝날 시 current_heading만큼 제자리에서 회전하여 0도로 초기화합니다.
   한 path 내에서 회전 누적량이 360° 이상이면, 부동소수점 오차나 누적 각도 오차가 발생할 수 있다고 가정하여 미리 정의한 HEAD_ANGLE_OFFSET 만큼 더 회전합니다. 이를 통해서 다음 path 시작시 방향 오차를 최소화합니다.
